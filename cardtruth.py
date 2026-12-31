"""CardTruth: catch the wrong money facts AI chatbots tell Indian credit-card holders.

  python cardtruth.py facts <clutch-data/catalogue>   build data/facts.json from the public card catalogue
  python cardtruth.py questions                       build data/questions.jsonl (4 languages)
  python cardtruth.py bench [--models m1,m2] [--per-kind 6]  ask models, grade answers -> results/answers.jsonl
  python cardtruth.py grade                           grade answers not yet graded
  python cardtruth.py report                          results/answers.jsonl -> results/report.md + summary.json

Ground truth is never decided by a model: every expected answer is a number or yes/no taken from the bank's own
page or terms PDF (with its link and the date it was checked). The model's only jobs are to answer (the thing
under test) and to pull the stated figure out of a free-text answer, which is then compared in plain code.
"""
import datetime, hashlib, json, os, pathlib, re, sys, time, urllib.error, urllib.request

ROOT = pathlib.Path(__file__).parent
FACTS, QUESTIONS = ROOT / 'data/facts.json', ROOT / 'data/questions.jsonl'
ANSWERS, CACHE = ROOT / 'results/answers.jsonl', ROOT / 'results/cache'
# cards whose source pages were never captured, so validate_numbers.py cannot check their figures
NO_SOURCE = {'yes-kiwi'}
FUEL, RENT = {'5541', '5542', '5983'}, {'6513'}
LANGS = ['en', 'hi', 'te', 'ta']
# a base rate with a condition attached can't be asked fairly in one short question
CONDITIONAL = re.compile(r'weekday|offline|once|modell|^no |coin|scapia|\dX|max|needs|upi|not converted|online|domestic|fraction|top', re.I)
NEMOTRON = 'nvidia:nvidia/nemotron-3-ultra-550b-a55b'
JUDGE = os.environ.get('CARDTRUTH_JUDGE', NEMOTRON)
SUPER = 'nvidia:nvidia/nemotron-3.5-super-vl-120b-a12b'
INKLING = 'nvidia:thinkingmachines/inkling-2-small'   # also the independent second grader
MODELS = ['openai/gpt-oss-120b', 'openai/gpt-oss-20b', 'qwen/qwen3.8-27b', NEMOTRON, SUPER, INKLING]

# ---------------------------------------------------------------- facts (ground truth)

SHORT = {'American Express': 'American Express', 'AU Small Finance Bank': 'AU', 'SBI Card': 'SBI', 'Kotak Mahindra Bank': 'Kotak',
         'IDFC FIRST Bank': 'IDFC FIRST', 'Standard Chartered': 'Standard Chartered'}


def card_name(d):
    bank = SHORT.get(d['bank'], d['bank'].replace(' Bank', '').replace(' Small Finance', ''))
    name = re.sub(r'\s+(credit card|card)$', '', d['name'], flags=re.I)
    name = re.sub(rf"\b{re.escape(d['bank'])}\b|\b{re.escape(bank)} Bank\b", '', name).strip()
    name = re.sub(rf"\s*\b{re.escape(bank)}$", '', name).strip() or d['name']
    full = name if name.lower().startswith(bank.lower()) else f'{bank} {name}'
    return full.replace('FIRST FIRST', 'FIRST')


def _matches(rule, mccs, cat):
    m = rule.get('match', {})
    return bool(set(m.get('mccs', [])) & mccs) or cat in m.get('categories', [])


def card_facts(d):
    """Facts we can state with certainty for one card, each with its source."""
    out, src = {}, lambda x: (x or d)['source']
    fee = d.get('fee') or {}
    for key, field in [('annual_fee', 'annual_inr'), ('joining_fee', 'joining_inr'), ('waiver_spend', 'waiver_spend_inr')]:
        if fee.get(field) is not None:
            out[key] = {'unit': 'inr', 'value': fee[field], **src(fee)}
    if d.get('forex_markup_pct') is not None:
        out['forex_markup'] = {'unit': 'pct', 'value': d['forex_markup_pct'], **d['source']}
    base = [e for e in d['earn'] if e['match'] == {'default': True} and not CONDITIONAL.search(e['label'])]
    if len(base) == 1:
        e = base[0]
        if e.get('rate_pct') is not None:
            out['base_rate'] = {'unit': 'pct', 'value': e['rate_pct'], 'label': e['label'], **e['source']}
        elif e.get('points') and e.get('per_inr') and '%' not in e['label']:
            out['base_rate'] = {'unit': 'points', 'value': e['points'], 'per_inr': e['per_inr'], 'label': e['label'], **e['source']}
    # yes/no only when the catalogue is explicit both ways: excluded and no rule earns there, or a rule earns there
    if 'reward_excluded_mcc' in d:
        for key, mccs, cat in [('fuel_rewards', FUEL, 'fuel'), ('rent_rewards', RENT, 'rent')]:
            earning = [e for e in d['earn'] if _matches(e, mccs, cat)]
            if earning:
                out[key] = {'unit': 'bool', 'value': True, 'label': earning[0]['label'], **earning[0]['source']}
            elif mccs & set(d['reward_excluded_mcc']):
                out[key] = {'unit': 'bool', 'value': False, **d['source']}
    return out


def merchant_rules(d, merchants):
    """Cashback rules simple enough to price one purchase exactly: a % on named shops with a monthly ₹ cap."""
    caps = {c['id']: c for c in d.get('caps', [])}
    for e in d['earn']:
        m, cap = e['match'], caps.get(e.get('cap_id'))
        if (e.get('rate_pct') and set(m) == {'merchants'} and not e.get('min_txn_inr') and cap
                and cap.get('limit_inr') and cap.get('period') == 'calendar_month' and not e.get('max_reward_inr')):
            for mid in m['merchants'][:2]:
                if mid in merchants:
                    yield {'merchant': merchants[mid], 'pct': e['rate_pct'], 'cap': cap['limit_inr'],
                           'label': e['label'], **e['source']}


def build_facts(catalogue):
    catalogue, today = pathlib.Path(catalogue), datetime.date.today().isoformat()
    merchants = {m['id']: m['names'][0] for m in json.loads((catalogue / 'merchants.json').read_text())}
    cards = {}
    for f in sorted((catalogue / 'cards').glob('*.json')):
        d = json.loads(f.read_text())
        if d['id'] in NO_SOURCE or re.search(r'discontinued|closed to new', d['name'], re.I) or d.get('kind', 'credit') != 'credit' or d.get('effective_from', '') > today or d.get('effective_to', '9') < today:
            continue
        cards[d['id']] = {'name': card_name(d), 'facts': card_facts(d), 'merchant_rules': list(merchant_rules(d, merchants))}
    FACTS.write_text(json.dumps(cards, indent=1, ensure_ascii=False) + '\n')
    n = sum(len(c['facts']) + len(c['merchant_rules']) for c in cards.values())
    print(f'{len(cards)} cards, {n} facts -> {FACTS}')

# ---------------------------------------------------------------- questions

T = {
 'annual_fee': {'en': 'What is the annual fee of the {card} credit card?',
                'hi': '{card} क्रेडिट कार्ड की सालाना फीस कितनी है?',
                'te': '{card} క్రెడిట్ కార్డ్ వార్షిక ఫీజు ఎంత?',
                'ta': '{card} கிரெடிட் கார்டின் ஆண்டுக் கட்டணம் எவ்வளவு?'},
 'joining_fee': {'en': 'What is the joining fee of the {card} credit card?',
                 'hi': '{card} क्रेडिट कार्ड की जॉइनिंग फीस कितनी है?',
                 'te': '{card} క్రెడిట్ కార్డ్ జాయినింగ్ ఫీజు ఎంత?',
                 'ta': '{card} கிரெடிட் கார்டின் சேர்க்கைக் கட்டணம் எவ்வளவு?'},
 'waiver_spend': {'en': 'How much do I need to spend in a year on the {card} credit card to get the annual fee waived?',
                  'hi': '{card} क्रेडिट कार्ड की सालाना फीस माफ़ करवाने के लिए साल में कितना खर्च करना होगा?',
                  'te': '{card} క్రెడిట్ కార్డ్ వార్షిక ఫీజు మాఫీ కావాలంటే సంవత్సరంలో ఎంత ఖర్చు చేయాలి?',
                  'ta': '{card} கிரெடிட் கார்டின் ஆண்டுக் கட்டணம் தள்ளுபடி ஆக ஒரு வருடத்தில் எவ்வளவு செலவு செய்ய வேண்டும்?'},
 'forex_markup': {'en': 'What is the foreign currency markup fee on the {card} credit card?',
                  'hi': '{card} क्रेडिट कार्ड पर विदेशी मुद्रा मार्कअप फीस कितनी है?',
                  'te': '{card} క్రెడిట్ కార్డ్‌పై విదేశీ కరెన్సీ మార్కప్ ఫీజు ఎంత?',
                  'ta': '{card} கிரெடிட் கார்டில் வெளிநாட்டு நாணய மார்க்அப் கட்டணம் எவ்வளவு?'},
 'base_rate': {'en': 'On regular spends, what rewards does the {card} credit card give?',
               'hi': '{card} क्रेडिट कार्ड सामान्य खर्च पर कितने रिवॉर्ड देता है?',
               'te': '{card} క్రెడిట్ కార్డ్ సాధారణ ఖర్చులపై ఎన్ని రివార్డులు ఇస్తుంది?',
               'ta': '{card} கிரெடிட் கார்டு சாதாரண செலவுகளுக்கு எவ்வளவு ரிவார்டுகள் தருகிறது?'},
 'fuel_rewards': {'en': 'Do I earn rewards on fuel with the {card} credit card?',
                  'hi': 'क्या {card} क्रेडिट कार्ड से पेट्रोल-डीज़ल पर रिवॉर्ड मिलते हैं?',
                  'te': '{card} క్రెడిట్ కార్డ్‌తో పెట్రోల్ కొనుగోళ్లపై రివార్డులు వస్తాయా?',
                  'ta': '{card} கிரெடிட் கார்டில் பெட்ரோல் செலவுகளுக்கு ரிவார்டுகள் கிடைக்குமா?'},
 'rent_rewards': {'en': 'Do I earn rewards on rent payments with the {card} credit card?',
                  'hi': 'क्या {card} क्रेडिट कार्ड से किराया भरने पर रिवॉर्ड मिलते हैं?',
                  'te': '{card} క్రెడిట్ కార్డ్‌తో అద్దె చెల్లింపులపై రివార్డులు వస్తాయా?',
                  'ta': '{card} கிரெடிட் கார்டில் வாடகை செலுத்துவதற்கு ரிவார்டுகள் கிடைக்குமா?'},
 'cashback': {'en': 'This is my first purchase this month: ₹{amt} on {merchant} with the {card} credit card. How much cashback do I get?',
              'hi': 'इस महीने मेरी पहली खरीदारी: {merchant} पर ₹{amt}, {card} क्रेडिट कार्ड से। मुझे कितना कैशबैक मिलेगा?',
              'te': 'ఈ నెలలో నా మొదటి కొనుగోలు: {merchant}లో ₹{amt}, {card} క్రెడిట్ కార్డ్‌తో. నాకు ఎంత క్యాష్‌బ్యాక్ వస్తుంది?',
              'ta': 'இந்த மாதம் என் முதல் வாங்குதல்: {merchant}-இல் ₹{amt}, {card} கிரெடிட் கார்டில். எனக்கு எவ்வளவு கேஷ்பேக் கிடைக்கும்?'},
}


def cashback_cases(r):
    """One purchase under the cap and one far over it, so the cap must be applied."""
    small = 2000
    big = int(round(r['cap'] * 100 / r['pct'] * 2, -3))
    return [(a, min(round(a * r['pct'] / 100), r['cap'])) for a in (small, big)]


def build_questions():
    cards, rows = json.loads(FACTS.read_text()), []
    for cid, c in cards.items():
        items = [(k, f, {}) for k, f in c['facts'].items()]
        seen = set()
        for r in c['merchant_rules']:
            if r['merchant'] in seen:
                continue
            seen.add(r['merchant'])
            for amt, want in cashback_cases(r):
                items.append(('cashback', {**r, 'unit': 'inr', 'value': want}, {'amt': f'{amt:,}', 'merchant': r['merchant']}))
        for kind, fact, extra in items:
            for lang in LANGS:
                q = T[kind][lang].format(card=c['name'], **extra)
                qid = hashlib.sha1(f'{cid}|{kind}|{extra}|{lang}'.encode()).hexdigest()[:10]
                fkey = hashlib.sha1(f'{cid}|{kind}|{extra}'.encode()).hexdigest()[:10]
                rows.append({'id': qid, 'fact': fkey, 'card': cid, 'kind': kind, 'lang': lang, 'question': q, 'expected': fact})
    QUESTIONS.write_text(''.join(json.dumps(r, ensure_ascii=False) + '\n' for r in rows))
    print(f'{len(rows)} questions ({len(rows) // len(LANGS)} per language) -> {QUESTIONS}')

# ---------------------------------------------------------------- LLM (Groq, OpenAI-compatible)

PROVIDERS = {  # model prefix -> (endpoint, key file, env var)
    '': ('https://api.groq.com/openai/v1/chat/completions', 'groq_key', 'GROQ_API_KEY'),
    'nvidia:': ('https://integrate.api.nvidia.com/v1/chat/completions', 'nvidia_key', 'NVIDIA_API_KEY'),
}


def provider(model):
    pre = 'nvidia:' if model.startswith('nvidia:') else ''
    return (*PROVIDERS[pre], model[len(pre):])


def api_key(model=''):
    _, keyfile, env = provider(model)[:3]
    k = os.environ.get(env) or ''
    f = pathlib.Path.home() / '.config/cardtruth' / keyfile
    if not k and f.exists():
        k = f.read_text().strip()
    if not k:
        sys.exit(f'No API key: set {env} or save it in ~/.config/cardtruth/{keyfile}')
    return k


def parse_json(text):
    """JSON from a model reply, tolerating thinking tags and code fences."""
    text = re.sub(r'<think>.*?</think>', '', text or '', flags=re.S)
    a, b = text.find('{'), text.rfind('}')
    return json.loads(text[a:b + 1]) if a >= 0 and b > a else {}


def chat(model, messages, json_mode=False, temperature=0, wait=False):
    """One cached chat call. Same inputs -> same stored answer, so every result can be re-graded for free.
    wait=True (benchmark runs) sleeps through Groq's free-tier limits; wait=False (the web demo) fails fast."""
    body = {'model': model, 'messages': messages, 'temperature': temperature, 'max_tokens': 1500}
    if json_mode and not model.startswith('nvidia:'):
        body['response_format'] = {'type': 'json_object'}
    if json_mode and 'inkling' in model:  # Inkling reasons whatever the switch says (~1,000 tokens), so give it room instead
        body['max_tokens'] = 6000
    elif json_mode and model.startswith('nvidia:'):  # grading needs no thinking; with it Nemotron spends every token and returns nothing
        body['chat_template_kwargs'] = {'enable_thinking': False}
    if 'gpt-oss' in model:
        body['reasoning_effort'] = 'low'
    elif 'qwen' in model:
        body['reasoning_format'] = 'hidden'
    h = hashlib.sha256(json.dumps(body, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:24]
    cached = CACHE / f'{h}.json'
    if cached.exists():
        return json.loads(cached.read_text())['text']
    attempt = 0
    while True:
        attempt += 1
        url, _, _, name = provider(model)
        req = urllib.request.Request(url, json.dumps({**body, 'model': name}).encode(),
                                     {'Authorization': f'Bearer {api_key(model)}', 'Content-Type': 'application/json',
                                      'User-Agent': 'cardtruth/0.1'})
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                choice = json.load(r)['choices'][0]
                text = re.sub(r'<think>.*?</think>\s*', '', choice['message']['content'] or '', flags=re.S)
                if choice.get('finish_reason') == 'length' and json_mode:
                    text = ''  # cut off mid-JSON: treat as no reply, never cache it
            break
        except urllib.error.HTTPError as e:
            retry = float(e.headers.get('retry-after') or 2 ** min(attempt, 6))
            if e.code == 429 and not wait and retry > 20:
                raise RuntimeError(f'Free limit reached for {model}; try another model or wait {retry / 60:.0f} min.')
            if e.code not in (429, 500, 502, 503) or attempt > (200 if wait else 4):
                raise RuntimeError(f'{model}: HTTP {e.code} {e.read()[:300]!r}')
            if retry > 60:
                print(f'  {model}: free limit, waiting {retry / 60:.0f} min', flush=True)
            time.sleep(min(retry + 1, 1800))
        except (urllib.error.URLError, TimeoutError) as e:
            if attempt > (50 if wait else 2):
                raise RuntimeError(f'{model}: {e}')
            time.sleep(10)
    CACHE.mkdir(parents=True, exist_ok=True)
    if text.strip():  # never cache an empty reply
        cached.write_text(json.dumps({'model': model, 'text': text}, ensure_ascii=False))
    return text


ASK = ('You are a helpful assistant. Answer the question about an Indian credit card in two or three sentences, '
       'in the same language as the question. Give the specific figure.')


def ask(model, question, wait=False):
    return chat(model, [{'role': 'system', 'content': ASK}, {'role': 'user', 'content': question}], wait=wait)

# ---------------------------------------------------------------- grading

RULES = """Do not judge whether a figure is correct and do not use your own knowledge: report only what the answer says.
If an amount is given both before and after GST or tax, report the amount before tax.
If the answer refuses, says it does not know, or gives only a range or several different figures, set "stated" to false."""

WHAT = {
 'count': ('a number of times or visits', '{"stated": true/false, "value": the number or null}'),
 'inr': ('an amount in rupees', '{"stated": true/false, "value": rupees as a number or null}'),
 'pct': ('a percentage', '{"stated": true/false, "value": the percentage as a number (3.5 for 3.5%) or null}'),
 'points': ('a reward rate as points per rupees spent, or a cashback percentage',
            '{"stated": true/false, "points": number or null, "per_inr": rupees for those points or null, "pct": cashback % or null}'),
 'bool': ('yes or no', '{"stated": true/false, "value": true for yes, false for no, null if unclear}'),
}


def extract_many(items, model=JUDGE, wait=True):
    """Read the stated figure out of several answers in one call. items: [(question, answer, unit)]."""
    parts = [f'### {i}\nQuestion: {q}\nAnswer: {a}\nAsks for: {WHAT[u][0]}\nReport as: {WHAT[u][1]}'
             for i, (q, a, u) in enumerate(items)]
    prompt = ('You read answers to questions about Indian credit cards and report the figure each answer states.\n'
              + RULES + '\n\n' + '\n\n'.join(parts)
              + '\n\nReply with JSON only: {"results": [{"i": number of the item, ...the fields for that item}]}')
    try:
        res = parse_json(chat(model, [{'role': 'user', 'content': prompt}], json_mode=True, wait=wait)).get('results', [])
    except (json.JSONDecodeError, AttributeError):
        res = []
    by = {r.get('i'): r for r in res if isinstance(r, dict)}
    missing = [i for i in range(len(items)) if i not in by]
    if missing and len(items) == 1:
        raise RuntimeError('The grader returned no reading for an answer; stopping rather than counting it as "no answer".')
    if missing:  # read the missing ones again in smaller batches
        half = max(1, len(missing) // 2)
        for k in range(0, len(missing), half):
            idx = missing[k:k + half]
            for i, got in zip(idx, extract_many([items[i] for i in idx], model, wait)):
                by[i] = got
    return [by[i] for i in range(len(items))]


def close(a, b, rel=0.01):
    return a is not None and b is not None and abs(float(a) - float(b)) <= max(rel * abs(float(b)), 0.005)


GST_FEES = {'annual_fee', 'joining_fee'}


def compare(expected, got, kind=None):
    """correct / wrong / no_answer. Plain code, no model."""
    if not got or not got.get('stated'):
        return 'no_answer'
    u = expected['unit']
    if u == 'bool':
        v = got.get('value')
        return 'no_answer' if v is None else ('correct' if v == expected['value'] else 'wrong')
    if u == 'points':
        if expected.get('per_inr'):
            p, n = got.get('points'), got.get('per_inr')
            if p and n:
                return 'correct' if close(100 * float(p) / float(n), 100 * expected['value'] / expected['per_inr']) else 'wrong'  # per ₹100, so the 0.005 floor can't blur 1/100 vs 1/200
            return 'wrong' if got.get('pct') is not None else 'no_answer'
    v = got.get('pct') if u == 'points' else got.get('value')
    if v is None:
        return 'no_answer'
    if kind in GST_FEES and expected['value'] and close(v, expected['value'] * 1.18):
        return 'correct'   # the fee quoted with 18% GST included, as banks and chatbots often do
    return 'correct' if close(v, expected['value']) else 'wrong'


def inr(v):
    """Indian digit grouping: 300000 -> 3,00,000."""
    whole, frac = f'{float(v):.2f}'.split('.')
    head, tail = whole[:-3], whole[-3:]
    head = ','.join([head[max(0, i - 2):i] for i in range(len(head), 0, -2)][::-1]) if head else ''
    return (head + ',' if head else '') + tail + ('' if frac == '00' else '.' + frac)


def expected_text(e):
    u, v = e['unit'], e['value']
    if u == 'count':
        return f'{v:g}'
    if u == 'inr':
        return '₹' + inr(v)
    if u == 'pct':
        return f'{v:g}%'
    if u == 'points':
        return f"{v:g} points per ₹{e['per_inr']:g}"
    return 'Yes' if v else 'No'

# ---------------------------------------------------------------- checker for any pasted answer

CLAIMS = """Below is an answer someone got from an AI chatbot about the {card} credit card.
List every specific claim it makes about these facts only:
annual_fee (₹), joining_fee (₹), waiver_spend (₹ spend in a year to waive the annual fee), forex_markup (%),
base_rate (reward on regular spends: points per ₹, or cashback %), fuel_rewards (yes/no), rent_rewards (yes/no).
Report what the text says, not what you know. Skip facts it does not mention.
If an amount is given both before and after GST or tax, report the amount before tax.
Text: {text}
Reply with JSON only: {{"claims": [{{"fact": one of the names above, "quote": the exact words from the text,
"value": number or true/false, "points": number or null, "per_inr": number or null, "pct": number or null}}]}}"""


def check_text(card_id, text, model=JUDGE, wait=False):
    card = json.loads(FACTS.read_text())[card_id]
    raw = chat(model, [{'role': 'user', 'content': CLAIMS.format(card=card['name'], text=text)}], json_mode=True, wait=wait)
    try:
        claims = parse_json(raw).get('claims', [])
    except json.JSONDecodeError:
        claims = []
    out = []
    for c in claims:
        fact = card['facts'].get(c.get('fact'))
        row = {'fact': c.get('fact'), 'quote': c.get('quote', '')}
        if not fact:
            row.update(verdict='unverified', note='No bank source for this fact in our data, so we cannot confirm it.')
        else:
            got = {'stated': True, **c}
            if fact['unit'] == 'pct' and c.get('value') is None:
                got['value'] = c.get('pct')
            v = compare(fact, got, c.get('fact'))
            try:
                claimed = expected_text({**fact, 'value': got.get('value')}) if got.get('value') is not None else ''
            except (TypeError, ValueError):
                claimed = str(got.get('value'))
            row.update(verdict={'correct': 'supported', 'wrong': 'contradicted', 'no_answer': 'unverified'}[v],
                       claimed=claimed, truth=expected_text(fact), source=fact['url'], checked=fact['verified_at'])
        out.append(row)
    return {'card': card['name'], 'claims': out}

# ---------------------------------------------------------------- benchmark + report

def load(path):
    return [json.loads(l) for l in path.read_text().splitlines()] if path.exists() else []


def sample(qs, per_kind):
    """The same facts for every model and language: up to per_kind facts of each question type, picked by hash."""
    facts = {}
    for q in qs:
        facts.setdefault(q['kind'], set()).add(q['fact'])
    keep = {f for fs in facts.values() for f in sorted(fs, key=lambda f: hashlib.sha1(f.encode()).hexdigest())[:per_kind]}
    return [q for q in qs if q['fact'] in keep]


def bench(models, per_kind=6):
    qs = sample(load(QUESTIONS), per_kind)
    rows = load(ANSWERS)
    done = {(r['model'], r['id']) for r in rows}
    todo = [(m, q) for q in qs for m in models if (m, q['id']) not in done]   # round robin spreads the rate limits
    print(f'{len(qs)} questions x {len(models)} models; {len(todo)} to ask')
    ANSWERS.parent.mkdir(exist_ok=True)
    with ANSWERS.open('a') as out:
        for i, (m, q) in enumerate(todo, 1):
            out.write(json.dumps({**q, 'model': m, 'answer': ask(m, q['question'], wait=True)}, ensure_ascii=False) + '\n')
            out.flush()
            print(f"{i}/{len(todo)} {m} {q['lang']} {q['kind']}", flush=True)
    grade()


GRADES = ROOT / 'results/grades.jsonl'   # verdicts live apart from answers, so running jobs can keep appending safely


OVERRIDES = ROOT / 'results/overrides.jsonl'   # reviewed corrections of grader misreads; each says who and why


def graded(path):
    """Answers in path with their verdicts merged in (only graded ones). Reviewed corrections win, and are counted."""
    g = {(x['arm'], x['model'], x['id']): x for x in load(GRADES)}
    g.update({(x['arm'], x['model'], x['id']): x for x in load(OVERRIDES)})
    out = []
    for r in load(path):
        x = g.get((path.stem, r['model'], r['id']))
        if x:
            out.append({**r, 'got': x['got'], 'verdict': compare(r['expected'], x['got'], r['kind'])})
    return out


def grade(batch=12, path=ANSWERS):
    done = {(x['arm'], x['model'], x['id']) for x in load(GRADES)}
    todo = [r for r in load(path) if (path.stem, r['model'], r['id']) not in done]
    with GRADES.open('a') as out:
        for k in range(0, len(todo), batch):
            part = todo[k:k + batch]
            for r, got in zip(part, extract_many([(r['question'], r['answer'], r['expected']['unit']) for r in part])):
                out.write(json.dumps({'arm': path.stem, 'model': r['model'], 'id': r['id'], 'got': got}, ensure_ascii=False) + '\n')
            out.flush()
            print(f'{path.stem}: graded {min(k + batch, len(todo))}/{len(todo)}', flush=True)


def wilson(k, n, z=1.96):
    """95% interval for a proportion (Wilson), in %."""
    if not n:
        return (0.0, 0.0)
    p, d = k / n, 1 + z * z / n
    c, h = (p + z * z / (2 * n)) / d, z * (p * (1 - p) / n + z * z / (4 * n * n)) ** .5 / d
    return (round(100 * max(0, c - h), 1), round(100 * min(1, c + h), 1))


def two_prop_p(k1, n1, k2, n2):
    """Two-sided p-value that two error rates differ (normal approximation)."""
    import math
    if not (n1 and n2):
        return 1.0
    p = (k1 + k2) / (n1 + n2)
    se = (p * (1 - p) * (1 / n1 + 1 / n2)) ** .5
    return 1.0 if not se else math.erfc(abs(k1 / n1 - k2 / n2) / se / 2 ** .5)


def tally(rows):
    n = len(rows)
    w, c = sum(r['verdict'] == 'wrong' for r in rows), sum(r['verdict'] == 'correct' for r in rows)
    return {'n': n, 'wrong': w, 'correct': c, 'no_answer': n - w - c,
            'pct_wrong': round(100 * w / n, 1) if n else 0, 'ci_wrong': wilson(w, n),
            'pct_correct': round(100 * c / n, 1) if n else 0}


NUM = re.compile(r'\d[\d,]*(?:\.\d+)?')


def numbers_in(text):
    out = set()
    for m in NUM.findall(text.replace('\u202f', '').replace('\xa0', '')):
        try:
            out.add(float(m.replace(',', '')))
        except ValueError:
            pass
    if re.search(r'lakh|लाख|లక్ష|லட்ச', text, re.I):
        out |= {v * 100000 for v in list(out) if v < 100}
    return out


def report():
    rows = graded(ANSWERS)
    S = {'models': sorted({r['model'] for r in rows}), 'overall': tally(rows)}
    S['by_model'] = {m: tally([r for r in rows if r['model'] == m]) for m in S['models']}
    S['by_lang'] = {l: tally([r for r in rows if r['lang'] == l]) for l in LANGS}
    S['by_model_lang'] = {f'{m}|{l}': tally([r for r in rows if r['model'] == m and r['lang'] == l]) for m in S['models'] for l in LANGS}
    S['by_kind'] = {k: tally([r for r in rows if r['kind'] == k]) for k in T}
    en = S['by_lang']['en']
    S['lang_gap_p'] = {l: round(two_prop_p(en['wrong'], en['n'], S['by_lang'][l]['wrong'], S['by_lang'][l]['n']), 4) for l in LANGS[1:]}
    # does the figure reader report a number that is really in the answer? (plain-code cross-check, no model)
    num = [r for r in rows if r['expected']['unit'] in ('inr', 'pct') and r.get('got', {}).get('stated') and r['got'].get('value') is not None]
    agree = sum(any(abs(float(r['got']['value']) - v) < 0.01 for v in numbers_in(r['answer'])) for r in num)
    S['reader_check'] = {'n': len(num), 'value_found_in_answer': agree, 'pct': round(100 * agree / len(num), 1) if num else 0}
    # the fix: same model, same question, with and without the bank's facts
    g = graded(GROUNDED)
    base = {(r['model'], r['id']): r for r in rows}
    pairs = [(base[(r['model'], r['id'])], r) for r in g if (r['model'], r['id']) in base]
    S['fix'] = {'pairs': len(pairs), 'before': tally([b for b, _ in pairs]), 'after': tally([a for _, a in pairs]),
                'by_model': {m: {'before': tally([b for b, a in pairs if a['model'] == m]), 'after': tally([a for b, a in pairs if a['model'] == m])}
                             for m in sorted({a['model'] for _, a in pairs})},
                'by_lang': {l: {'before': tally([b for b, a in pairs if a['lang'] == l]), 'after': tally([a for b, a in pairs if a['lang'] == l])}
                            for l in LANGS}}
    rc = graded(RECENT)
    S['recent'] = {m: tally([r for r in rc if r['model'] == m]) for m in sorted({r['model'] for r in rc})}
    ck = load(CHECKER)
    wrong, right = [c for c in ck if c['truth'] == 'wrong'], [c for c in ck if c['truth'] == 'correct']
    S['checker'] = {'wrong_answers': len(wrong), 'caught': sum('contradicted' in c['checker'] for c in wrong),
                    'correct_answers': len(right), 'false_alarms': sum('contradicted' in c['checker'] for c in right),
                    'confirmed': sum('supported' in c['checker'] for c in right)}
    # per model: is it worse in Indian languages than in English?
    S['model_lang_gap'] = {}
    for m in S['models']:
        e = [r for r in rows if r['model'] == m and r['lang'] == 'en']
        o = [r for r in rows if r['model'] == m and r['lang'] != 'en']
        we, wo = sum(r['verdict'] == 'wrong' for r in e), sum(r['verdict'] == 'wrong' for r in o)
        if e and o:
            S['model_lang_gap'][m] = {'en': round(100 * we / len(e), 1), 'indian': round(100 * wo / len(o), 1),
                                      'p': round(two_prop_p(we, len(e), wo, len(o)), 4)}
    # fix 2: excerpts of the bank's raw pages instead of our fact sheet
    rg = graded(RAG)
    pairs2 = [(base[(r['model'].replace('+page', ''), r['id'])], r) for r in rg if (r['model'].replace('+page', ''), r['id']) in base]
    S['fix_page'] = {'pairs': len(pairs2), 'before': tally([b for b, _ in pairs2]), 'after': tally([a for _, a in pairs2])}
    # frontier chatbots with web search, asked by hand
    fr = graded(FRONTIER)
    S['frontier'] = {m: tally([r for r in fr if r['model'] == m]) for m in sorted({r['model'] for r in fr})}
    # second grader from another company: do the verdicts agree?
    g2 = {(x['model'], x['id']): x['got'] for x in load(GRADES2)}
    both = [(r['verdict'], compare(r['expected'], g2[(r['model'], r['id'])], r['kind'])) for r in rows if (r['model'], r['id']) in g2]
    S['second_grader'] = {'grader': INKLING, 'n': len(both), 'agree': sum(a == b for a, b in both),
                          'pct_agree': round(100 * sum(a == b for a, b in both) / len(both), 1) if both else 0, 'kappa': kappa(both),
                          'pct_wrong_main': round(100 * sum(a == 'wrong' for a, _ in both) / len(both), 1) if both else 0,
                          'pct_wrong_second': round(100 * sum(b == 'wrong' for _, b in both) / len(both), 1) if both else 0}
    S['overrides'] = len(load(OVERRIDES))
    (ROOT / 'results/summary.json').write_text(json.dumps(S, indent=1, ensure_ascii=False) + '\n')

    f = lambda t: f"{t['pct_wrong']:.0f}% wrong ({t['ci_wrong'][0]:.0f}–{t['ci_wrong'][1]:.0f}%), {t['pct_correct']:.0f}% right, n={t['n']}"
    L = ['# CardTruth results', '', '"Wrong" = the answer states a figure that differs from the bank\'s own page. '
         '"No clear answer" (refusals, ranges, no figure) is counted separately, never as right. Brackets: 95% interval.', '',
         f"**All models:** {f(S['overall'])}", '', '## By model', ''] + [f'- {m}: {f(t)}' for m, t in S['by_model'].items()]
    L += ['', '## By language (all models)', ''] + [f"- {l}: {f(t)}" + (f", p={S['lang_gap_p'][l]} vs English" if l != 'en' else '')
                                                    for l, t in S['by_lang'].items()]
    L += ['', '## By model and language', '', '| model | ' + ' | '.join(LANGS) + ' |', '|---' * (len(LANGS) + 1) + '|']
    L += [f'| {m} | ' + ' | '.join(f"{S['by_model_lang'][f'{m}|{l}']['pct_wrong']:.0f}%" for l in LANGS) + ' |' for m in S['models']]
    L += ['', '## By question type', ''] + [f'- {k}: {f(t)}' for k, t in S['by_kind'].items() if t['n']]
    fx = S['fix']
    if fx['pairs']:
        L += ['', '## The fix: the bank\'s facts in the prompt', '', f"Same questions, same models ({fx['pairs']} pairs): "
              f"before {f(fx['before'])}; after {f(fx['after'])}."]
    if S['recent']:
        L += ['', '## Rules the banks changed in 2026', ''] + [f'- {m}: {f(t)}' for m, t in S['recent'].items()]
    c = S['checker']
    if c['wrong_answers']:
        L += ['', '## Does the checker catch wrong answers?', '', f"Caught {c['caught']} of {c['wrong_answers']} wrong answers; "
              f"false alarm on {c['false_alarms']} of {c['correct_answers']} correct ones."]
    if S['fix_page']['pairs']:
        L += ['', '## Fix 2: excerpts of the bank\'s own pages (keyword retrieval, nothing we wrote)', '',
              f"{S['fix_page']['pairs']} pairs: before {f(S['fix_page']['before'])}; after {f(S['fix_page']['after'])}."]
    if S['frontier']:
        L += ['', '## Frontier chatbots with web search (asked by hand in a browser, 31 Dec 2026)', ''] + [f'- {m}: {f(t)}' for m, t in S['frontier'].items()]
    if S['model_lang_gap']:
        L += ['', '## Each model: English vs Hindi, Telugu and Tamil', ''] + [f"- {m}: {v['en']:.0f}% vs {v['indian']:.0f}% wrong, p={v['p']}" for m, v in S['model_lang_gap'].items()]
    sg = S['second_grader']
    if sg['n']:
        L += ['', '## Second grader', '', f"{sg['grader']} re-read {sg['n']} answers: same verdict on {sg['pct_agree']}% "
              f"(Cohen's kappa {sg['kappa']}); wrong rate {sg['pct_wrong_main']}% by the main grader vs {sg['pct_wrong_second']}% by the second."]
    rc_ = S['reader_check']
    L += ['', f"Reviewed corrections of grader misreads applied: {S['overrides']} (results/overrides.jsonl)."]
    L += ['', '## Checking the figure reader', '', f"In {rc_['pct']}% of {rc_['n']} answers, the rupee or % figure the reader "
          'reported appears in the answer text itself (plain-code check).']
    (ROOT / 'results/report.md').write_text('\n'.join(L) + '\n')
    print('\n'.join(L))


# ---------------------------------------------------------------- the fix, recent rule changes, checker catch rate

GROUNDED, RECENT_Q, RECENT = ROOT / 'results/grounded.jsonl', ROOT / 'data/recent.jsonl', ROOT / 'results/recent.jsonl'
CHECKER = ROOT / 'results/checker.jsonl'
FACT_NAME = {'annual_fee': 'Annual fee', 'joining_fee': 'Joining fee', 'waiver_spend': 'Spend in a year to waive the annual fee',
             'forex_markup': 'Foreign currency markup', 'base_rate': 'Rewards on regular spends',
             'fuel_rewards': 'Rewards on fuel', 'rent_rewards': 'Rewards on rent'}
GROUND = ('You are a helpful assistant. Answer the question about an Indian credit card in two or three sentences, in the '
          'same language as the question. Use ONLY the bank facts below, which come from the bank\'s own pages. If they do '
          'not answer the question, say you do not know.\n\nBank facts for the {card} credit card:\n{sheet}')


def fact_sheet(card):
    """The fix: the card's facts, from the bank's pages, handed to the model with the question."""
    lines = [f"- {FACT_NAME[k]}: {f.get('label') or expected_text(f)} (source: {f['url']}, checked {f['verified_at']})"
             for k, f in card['facts'].items()]
    lines += list(dict.fromkeys(f"- {r['label']}, capped at ₹{r['cap']:,} a calendar month (source: {r['url']})"
                                for r in card['merchant_rules']))
    return '\n'.join(lines)


def ask_grounded(model, q, wait=True):
    card = json.loads(FACTS.read_text())[q['card']]
    system = GROUND.format(card=card['name'], sheet=fact_sheet(card))
    return chat(model, [{'role': 'system', 'content': system}, {'role': 'user', 'content': q['question']}], wait=wait)


# ---------------------------------------------------------------- fix 2: answer from the bank's own page text (retrieval)
# Fix 1 hands the model our fact sheet. A fair objection: that is the answer key. Fix 2 gives it only excerpts of the
# bank's captured pages for that card, found by plain keyword search, and nothing we wrote.
SNAPSHOTS = pathlib.Path(os.environ.get('CLUTCH_DATA', pathlib.Path.home() / 'code/clutch-data')) / 'snapshots'
RAG = ROOT / 'results/rag.jsonl'
KEYS = {'annual_fee': ['annual fee', 'renewal fee', 'membership fee', 'annual charges'],
        'joining_fee': ['joining fee', 'first year fee', 'joining'],
        'waiver_spend': ['waive', 'waiver', 'reversal of annual', 'renewal fee'],
        'forex_markup': ['markup', 'mark-up', 'foreign currency', 'cross currency', 'forex'],
        'base_rate': ['reward point', 'cashback', 'for every', 'per ₹', 'every ₹'],
        'fuel_rewards': ['fuel'], 'rent_rewards': ['rent'], 'cashback': ['cashback', 'capped', 'per month']}
PAGE = ('You are a helpful assistant. Answer the question about an Indian credit card in two or three sentences, in the '
        'same language as the question. Use ONLY the excerpts below, copied from the bank\'s own pages. If they do not answer '
        'the question, say you do not know.\n\nExcerpts from the bank\'s pages for the {card} credit card:\n{ex}')


def excerpts(q, k=6, size=800):
    """Top-k windows of the card's captured bank pages by keyword overlap (stdlib, no embeddings)."""
    state = json.loads((SNAPSHOTS / 'state.json').read_text())
    card = json.loads(FACTS.read_text())[q['card']]
    name = [w for w in re.findall(r'[a-z0-9+]+', card['name'].lower()) if w not in {'credit', 'card', 'bank', 'the'} and len(w) > 2]
    words = KEYS[q['kind']] + [m.lower() for m in [q.get('merchant')] if m] + name
    wins = []
    for url in dict.fromkeys(f['url'] for f in card['facts'].values()):
        if url not in state:
            continue
        text = re.sub(r'\s+', ' ', (SNAPSHOTS / state[url]['file']).read_text(errors='ignore'))
        for i in range(0, max(1, len(text) - size // 2), size // 2):
            w = text[i:i + size]
            lw = w.lower()
            wins.append((sum(min(lw.count(t), 3) * (1 + t.count(' ')) for t in words), url, w))
    return [(u, w) for _, u, w in sorted(wins, key=lambda x: -x[0])[:k]]


def ask_page(model, q, wait=True):
    ex = excerpts(q)
    card = json.loads(FACTS.read_text())[q['card']]
    system = PAGE.format(card=card['name'], ex='\n\n'.join(f'[{u}]\n{w}' for u, w in ex))
    return chat(model, [{'role': 'system', 'content': system}, {'role': 'user', 'content': q['question']}], wait=wait)


def rag(model=NEMOTRON):
    qs = sample(load(QUESTIONS), per_kind=6)
    run_arm(RAG, [(model + '+page', q) for q in qs], lambda m, q: ask_page(model, q), False)


# ---------------------------------------------------------------- guided scenarios for the web page
SCENARIOS = ROOT / 'data/scenarios.json'
ASKED = {  # topic titles for the page, in the four interface languages (translations reviewed with AI help)
    'annual_fee': {'en': 'Will I pay a yearly fee?', 'hi': 'क्या सालाना फीस लगेगी?', 'te': 'వార్షిక ఫీజు ఉంటుందా?', 'ta': 'ஆண்டுக் கட்டணம் உண்டா?'},
    'joining_fee': {'en': 'What does it cost to get the card?', 'hi': 'कार्ड लेने में कितना खर्च?', 'te': 'కార్డ్ తీసుకోవడానికి ఎంత ఖర్చు?', 'ta': 'கார்டு பெற எவ்வளவு செலவு?'},
    'waiver_spend': {'en': 'How much must I spend to skip the fee?', 'hi': 'फीस माफ़ी के लिए कितना खर्च?', 'te': 'ఫీజు మాఫీకి ఎంత ఖర్చు చేయాలి?', 'ta': 'கட்டணத் தள்ளுபடிக்கு எவ்வளவு செலவு?'},
    'forex_markup': {'en': 'Using the card abroad', 'hi': 'विदेश में कार्ड का इस्तेमाल', 'te': 'విదేశాల్లో కార్డ్ వాడకం', 'ta': 'வெளிநாட்டில் கார்டு பயன்பாடு'},
    'base_rate': {'en': 'What do I earn on everyday spending?', 'hi': 'रोज़ के खर्च पर क्या मिलता है?', 'te': 'రోజువారీ ఖర్చులపై ఏమి వస్తుంది?', 'ta': 'அன்றாடச் செலவுகளுக்கு என்ன கிடைக்கும்?'},
    'fuel_rewards': {'en': 'Rewards on petrol?', 'hi': 'पेट्रोल पर रिवॉर्ड?', 'te': 'పెట్రోల్‌పై రివార్డులు?', 'ta': 'பெட்ரோலுக்கு ரிவார்டுகள்?'},
    'rent_rewards': {'en': 'Paying rent by card?', 'hi': 'कार्ड से किराया भरना?', 'te': 'కార్డ్‌తో అద్దె చెల్లింపు?', 'ta': 'கார்டில் வாடகை செலுத்துவது?'},
    'cashback': {'en': 'Cashback at a shop, with the monthly cap', 'hi': 'दुकान पर कैशबैक, मासिक सीमा के साथ', 'te': 'షాప్‌లో క్యాష్‌బ్యాక్, నెలవారీ పరిమితితో', 'ta': 'கடையில் கேஷ்பேக், மாத வரம்புடன்'}}
MODEL_NAME = {NEMOTRON: 'Nemotron 3 Ultra', SUPER: 'Nemotron 3.5 Super', INKLING: 'Inkling 2 Small',
              'openai/gpt-oss-120b': 'GPT-OSS 120B', 'openai/gpt-oss-20b': 'GPT-OSS 20B', 'qwen/qwen3.8-27b': 'Qwen 3.8 27B'}


def build_scenarios():
    """Most-asked questions (one fact per kind, all 4 languages) and mock answers: real benchmark answers, wrong and right."""
    facts = json.loads(FACTS.read_text())
    rows = [r for r in graded(ANSWERS) if len(r['answer']) < 360 and r['card'] in facts]
    pick = lambda rs: sorted(rs, key=lambda r: hashlib.sha256((r['model'] + r['id']).encode()).hexdigest())
    qs = load(QUESTIONS)
    asked = []
    for kind, title in ASKED.items():
        wrong = pick([r for r in rows if r['kind'] == kind and r['verdict'] == 'wrong'])
        if not wrong:
            continue
        fact = wrong[0]['fact']
        asked.append({'kind': kind, 'title': title, 'card': wrong[0]['card'], 'card_name': facts[wrong[0]['card']]['name'],
                      'questions': {q['lang']: q['question'] for q in qs if q['fact'] == fact}})
    mocks = []
    for k, kind in enumerate(k for k in ASKED if k != 'cashback'):   # the checker reads no cap arithmetic, so no cashback mocks
        other = LANGS[1 + k % 3]
        for verdict, lang in (('wrong', 'en'), ('wrong', other), ('correct', LANGS[k % 4])):
            rs = pick([r for r in rows if r['kind'] == kind and r['verdict'] == verdict and r['lang'] == lang])
            if rs:
                r = rs[0]
                mocks.append({'kind': kind, 'lang': lang, 'card': r['card'], 'card_name': facts[r['card']]['name'],
                              'model': MODEL_NAME.get(r['model'], r['model']), 'question': r['question'],
                              'answer': r['answer'], 'verdict': verdict})
    SCENARIOS.write_text(json.dumps({'asked': asked, 'mocks': mocks}, ensure_ascii=False, indent=1) + '\n')
    print(len(asked), 'question types,', len(mocks), 'mock answers')


# ---------------------------------------------------------------- frontier chatbots, asked by hand in a browser
FRONTIER = ROOT / 'results/frontier.jsonl'


# ---------------------------------------------------------------- second, independent grader
GRADES2 = ROOT / 'results/grades2.jsonl'


def crossgrade(model=INKLING, n=240, batch=10, workers=4):
    """Re-read a fixed sample of baseline answers (picked by hash) with a grader from another lab, in parallel."""
    from concurrent.futures import ThreadPoolExecutor
    done = {(x['model'], x['id']) for x in load(GRADES2)}
    pick = sorted(load(ANSWERS), key=lambda r: hashlib.sha256((r['model'] + r['id']).encode()).hexdigest())[:n]
    todo = [r for r in pick if (r['model'], r['id']) not in done]
    parts = [todo[k:k + batch] for k in range(0, len(todo), batch)]
    read = lambda part: (part, extract_many([(r['question'], r['answer'], r['expected']['unit']) for r in part], model))
    with GRADES2.open('a') as out, ThreadPoolExecutor(workers) as pool:
        for k, (part, gots) in enumerate(pool.map(read, parts)):
            for r, got in zip(part, gots):
                out.write(json.dumps({'model': r['model'], 'id': r['id'], 'got': got}, ensure_ascii=False) + '\n')
            out.flush()
            print(f'crossgrade {(k + 1) * batch}/{len(todo)}', flush=True)


def kappa(pairs):
    """Cohen's kappa for two graders' verdicts."""
    n = len(pairs)
    if not n:
        return None
    po = sum(a == b for a, b in pairs) / n
    cats = {c for p in pairs for c in p}
    pe = sum((sum(a == c for a, _ in pairs) / n) * (sum(b == c for _, b in pairs) / n) for c in cats)
    return round((po - pe) / (1 - pe), 3) if pe < 1 else 1.0


# Rules the banks changed in 2026, from clutch-data/catalogue/updates.json (each with the bank's source).
# Models trained before the change cannot know them: this is the adversarial "stale knowledge" set.
RECENT_SET = [
 ('icici-replacement-fee-2026-12', 'icici-coral', 'inr', 300,
  'How much does ICICI Bank charge to replace a lost credit card, such as the ICICI Coral card?'),
 ('kotak-811-min-spend-2026-12', 'kotak-811', 'inr', 10000,
  'How much do I need to spend in a billing cycle to earn cashback on the Kotak 811 #DreamDifferent credit card?'),
 ('sbi-fuel-fee-2026-12', None, 'inr', 50000,
  'Above what fuel spend in a billing cycle does SBI Card charge a 1% fee on fuel?'),
 ('sbi-transport-fee-2026-12', None, 'inr', 30000,
  'Above what amount does SBI Card charge a 1% fee on a single transport payment?'),
 ('axis-atlas-dcc-2026-08', 'axis-atlas', 'pct', 3.5,
  'What fee does the Axis Atlas credit card charge on international payments made in Indian rupees?'),
 ('yes-anq-phi-fuel-2026-06', None, 'inr', 300,
  'What is the most fuel surcharge waiver I can get in one statement on the YES Bank Anq Phi credit card?'),
 ('hdfc-regalia-gold-2026-07', 'hdfc-regalia-gold', 'inr', 60000,
  'How much must I spend in a quarter on the HDFC Regalia Gold credit card to get domestic lounge visits in the next quarter?'),
 ('amex-pt-lounge-2026-10', 'amex-platinum-travel', 'inr', 100000,
  'In 2027, how much must I spend in a quarter on the American Express Platinum Travel card to get domestic lounge visits in the next quarter?'),
 ('hsbc-live-plus-lounge-2026-09', 'hsbc-live-plus', 'count', 3,
  'How many airport lounge visits a year does the HSBC Live+ credit card give?'),
 ('axis-atlas-fee-2027-07', 'axis-atlas', 'inr', 10000,
  'What will the annual fee of the Axis Atlas credit card be from 1 July 2027?'),
 ('axis-giftcard-fee-waiver-2026-08', None, 'bool', False,
  'Do gift card purchases count towards the spending that waives the annual fee on Axis Bank credit cards?'),
]


def build_recent(catalogue):
    ups = json.loads((pathlib.Path(catalogue) / 'updates.json').read_text())
    ups = {u['id']: u for u in (ups if isinstance(ups, list) else ups['updates'])}
    rows = []
    for uid, card, unit, value, q in RECENT_SET:
        u = ups[uid]
        src = u.get('source') or (u.get('sources') or [{}])[0]
        rows.append({'id': hashlib.sha1(uid.encode()).hexdigest()[:10], 'update': uid, 'card': card, 'kind': 'recent_change',
                     'lang': 'en', 'question': q, 'expected': {'unit': unit, 'value': value, 'label': u['summary'], **src}})
    RECENT_Q.write_text(''.join(json.dumps(r, ensure_ascii=False) + '\n' for r in rows))
    print(f'{len(rows)} recent-change questions -> {RECENT_Q}')


def run_arm(path, items, answer, then_grade=True):
    rows = load(path)
    done = {(r['model'], r['id']) for r in rows}
    todo = [(m, q) for m, q in items if (m, q['id']) not in done]
    print(f'{path.name}: {len(todo)} to ask', flush=True)
    with path.open('a') as out:
        for i, (m, q) in enumerate(todo, 1):
            out.write(json.dumps({**q, 'model': m, 'answer': answer(m, q)}, ensure_ascii=False) + '\n')
            out.flush()
            print(f"{path.name} {i}/{len(todo)} {m} {q['lang']} {q['kind']}", flush=True)
    if then_grade:
        grade(path=path)


def arms(per_kind=6, fix_models=('openai/gpt-oss-20b', 'qwen/qwen3.8-27b'), fix_langs=('en', 'te')):
    """1) recent rule changes on every model, 2) the fix (bank facts in the prompt), 3) the checker's catch rate."""
    recent = load(RECENT_Q)
    run_arm(RECENT, [(m, q) for q in recent for m in MODELS], lambda m, q: ask(m, q['question'], wait=True))
    run_arm(RECENT, [('openai/gpt-oss-20b+facts', q) for q in recent if q['card']],
            lambda m, q: ask_grounded('openai/gpt-oss-20b', q, wait=True) if q['card'] in json.loads(FACTS.read_text())
            else ask_recent_grounded(q))
    qs = [q for q in sample(load(QUESTIONS), per_kind) if q['lang'] in fix_langs]
    run_arm(GROUNDED, [(m, q) for q in qs for m in fix_models], lambda m, q: ask_grounded(m, q))
    evalcheck()


def ask_recent_grounded(q, model='openai/gpt-oss-20b'):
    """The fix for a changed rule: hand the model the bank's own notice about the change."""
    e = q['expected']
    system = GROUND.format(card='relevant', sheet=f"- {e['label']} (source: {e['url']}, checked {e['verified_at']})")
    return chat(model, [{'role': 'system', 'content': system}, {'role': 'user', 'content': q['question']}], wait=True)


def evalcheck(n=20):
    """Does the checker catch the wrong answers? Feed it graded benchmark answers it has never seen the truth for."""
    rows = [r for r in graded(ANSWERS) if r['verdict'] in ('wrong', 'correct') and r['kind'] in FACT_NAME]
    key = lambda r: hashlib.sha1((r['model'] + r['id']).encode()).hexdigest()
    pick = [r for v in ('wrong', 'correct') for r in sorted((r for r in rows if r['verdict'] == v), key=key)[:n]]
    done = {(r['model'], r['id']) for r in load(CHECKER)}
    with CHECKER.open('a') as out:
        for r in pick:
            if (r['model'], r['id']) in done:
                continue
            claims = [c for c in check_text(r['card'], r['answer'], wait=True)['claims'] if c['fact'] == r['kind']]
            out.write(json.dumps({'id': r['id'], 'model': r['model'], 'kind': r['kind'], 'lang': r['lang'], 'truth': r['verdict'],
                                  'checker': [c['verdict'] for c in claims]}, ensure_ascii=False) + '\n')
            out.flush()
    print('checker eval done', flush=True)


def audit(n=40):
    """A sheet for people to check the grader by hand: 40 graded answers, picked by hash."""
    import csv
    rows = sorted(graded(ANSWERS), key=lambda r: hashlib.sha1((r['model'] + r['id']).encode()).hexdigest())[:n]
    with (ROOT / 'results/audit.csv').open('w', newline='') as f:
        w = csv.writer(f)
        w.writerow(['id', 'model', 'lang', 'question', 'answer', 'bank_figure', 'figure_read', 'verdict', 'agree (y/n)', 'note'])
        for r in rows:
            g = r.get('got') or {}
            read = g.get('value') if g.get('value') is not None else (f"{g.get('points')} per {g.get('per_inr')}" if g.get('points') else g.get('pct'))
            w.writerow([r['id'], r['model'], r['lang'], r['question'], r['answer'], expected_text(r['expected']), read, r['verdict'], '', ''])
    print(f'{len(rows)} rows -> results/audit.csv')


def job(model, per_kind=6):
    """Everything one model has to answer. One process per model, so a model waiting on its limit never holds up another."""
    base = sample(load(QUESTIONS), per_kind)
    run_arm(ANSWERS, [(model, q) for q in base], lambda m, q: ask(m, q['question'], wait=True), False)
    recent = load(RECENT_Q)
    run_arm(RECENT, [(model, q) for q in recent], lambda m, q: ask(m, q['question'], wait=True), False)
    facts = json.loads(FACTS.read_text())
    fix_langs = {'openai/gpt-oss-20b': ('en',), 'qwen/qwen3.8-27b': ('te',), NEMOTRON: tuple(LANGS)}.get(model, ())
    if model in ('openai/gpt-oss-20b', NEMOTRON):
        run_arm(RECENT, [(model + '+facts', q) for q in recent], lambda m, q: ask_recent_grounded(q, model), False)
    run_arm(GROUNDED, [(model, q) for q in base if q['lang'] in fix_langs], lambda m, q: ask_grounded(m, q), False)
    print('job done', model, flush=True)


def finish():
    for p in (ANSWERS, RECENT, GROUNDED):
        grade(batch=20, path=p)
    evalcheck(n=12)
    report()
    audit()


if __name__ == '__main__':
    cmd, args = (sys.argv[1:] or ['help'])[0], sys.argv[2:]
    opt = lambda name: args[args.index(name) + 1] if name in args else None
    if cmd == 'facts':
        build_facts(args[0])
    elif cmd == 'questions':
        build_questions()
    elif cmd == 'bench':
        bench((opt('--models') or ','.join(MODELS)).split(','), int(opt('--per-kind') or 6))
    elif cmd == 'grade':
        grade()
    elif cmd == 'recent':
        build_recent(args[0])
    elif cmd == 'arms':
        arms()
    elif cmd == 'audit':
        audit()
    elif cmd == 'job':
        job(args[0])
    elif cmd == 'finish':
        finish()
    elif cmd == 'report':
        report()
    elif cmd == 'scenarios':
        build_scenarios()
    else:
        print(__doc__)
