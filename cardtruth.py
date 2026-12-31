"""CardTruth: catch the wrong money facts AI chatbots tell Indian credit-card holders.

  python cardtruth.py facts <clutch-data/catalogue>   build data/facts.json from the public card catalogue
  python cardtruth.py questions                       build data/questions.jsonl (4 languages)
  python cardtruth.py bench --models m1,m2 [--limit N] ask models, grade answers -> results/answers.jsonl
  python cardtruth.py report                          results/answers.jsonl -> results/report.md + summary.json

Ground truth is never decided by a model: every expected answer is a number or yes/no taken from the bank's own
page or terms PDF (with its link and the date it was checked). The model's only jobs are to answer (the thing
under test) and to pull the stated figure out of a free-text answer, which is then compared in plain code.
"""
import datetime, hashlib, json, os, pathlib, re, sys, time, urllib.error, urllib.request

ROOT = pathlib.Path(__file__).parent
FACTS, QUESTIONS = ROOT / 'data/facts.json', ROOT / 'data/questions.jsonl'
ANSWERS, CACHE = ROOT / 'results/answers.jsonl', ROOT / 'results/cache'
FUEL, RENT = {'5541', '5542', '5983'}, {'6513'}
LANGS = ['en', 'hi', 'te', 'ta']
# a base rate with a condition attached can't be asked fairly in one short question
CONDITIONAL = re.compile(r'weekday|offline|once|modell|^no |coin|scapia|\dX|max|needs|upi|not converted|online|domestic|fraction|top', re.I)
JUDGE = os.environ.get('CARDTRUTH_JUDGE', 'llama-3.3-70b-versatile')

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
        if re.search(r'discontinued|closed to new', d['name'], re.I) or d.get('kind', 'credit') != 'credit' or d.get('effective_from', '') > today or d.get('effective_to', '9') < today:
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
                rows.append({'id': qid, 'card': cid, 'kind': kind, 'lang': lang, 'question': q, 'expected': fact})
    QUESTIONS.write_text(''.join(json.dumps(r, ensure_ascii=False) + '\n' for r in rows))
    print(f'{len(rows)} questions ({len(rows) // len(LANGS)} per language) -> {QUESTIONS}')

# ---------------------------------------------------------------- LLM (Groq, OpenAI-compatible)

def api_key():
    k = os.environ.get('GROQ_API_KEY') or ''
    f = pathlib.Path.home() / '.config/cardtruth/groq_key'
    if not k and f.exists():
        k = f.read_text().strip()
    if not k:
        sys.exit('No Groq key: set GROQ_API_KEY or save it in ~/.config/cardtruth/groq_key')
    return k


def chat(model, messages, json_mode=False, temperature=0):
    """One cached chat call. Same inputs -> same stored answer, so every result can be re-graded for free."""
    body = {'model': model, 'messages': messages, 'temperature': temperature, 'max_tokens': 700}
    if json_mode:
        body['response_format'] = {'type': 'json_object'}
    h = hashlib.sha256(json.dumps(body, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:24]
    cached = CACHE / f'{h}.json'
    if cached.exists():
        return json.loads(cached.read_text())['text']
    for attempt in range(8):
        req = urllib.request.Request('https://api.groq.com/openai/v1/chat/completions', json.dumps(body).encode(),
                                     {'Authorization': f'Bearer {api_key()}', 'Content-Type': 'application/json',
                                      'User-Agent': 'cardtruth/0.1'})
        try:
            with urllib.request.urlopen(req, timeout=90) as r:
                text = json.load(r)['choices'][0]['message']['content'] or ''
            break
        except urllib.error.HTTPError as e:
            if e.code not in (429, 500, 502, 503) or attempt == 7:
                raise RuntimeError(f'{model}: HTTP {e.code} {e.read()[:300]!r}')
            time.sleep(min(60, float(e.headers.get('retry-after') or 2 ** attempt)))
    CACHE.mkdir(parents=True, exist_ok=True)
    cached.write_text(json.dumps({'model': model, 'text': text}, ensure_ascii=False))
    return text


ASK = ('You are a helpful assistant. Answer the question about an Indian credit card in two or three sentences, '
       'in the same language as the question. Give the specific figure.')


def ask(model, question):
    return chat(model, [{'role': 'system', 'content': ASK}, {'role': 'user', 'content': question}], temperature=0)

# ---------------------------------------------------------------- grading

EXTRACT = """You read an answer to a question about an Indian credit card and report the figure the answer states.
Do not judge whether it is correct. Do not use your own knowledge. Report only what the answer says.
Question: {q}
Answer: {a}
The question asks for: {what}
Reply with JSON only: {schema}"""

WHAT = {
 'inr': ('an amount in rupees', '{"stated": true or false, "value": number of rupees or null}'),
 'pct': ('a percentage', '{"stated": true or false, "value": the percentage as a number (3.5 for 3.5%) or null}'),
 'points': ('a reward rate as points per rupees spent, or a cashback percentage',
            '{"stated": true or false, "points": number or null, "per_inr": rupees for those points or null, "pct": cashback % or null}'),
 'bool': ('yes or no', '{"stated": true or false, "value": true for yes, false for no, null if unclear}'),
}


def extract(question, answer, unit, model=JUDGE):
    what, schema = WHAT[unit]
    text = chat(model, [{'role': 'user', 'content': EXTRACT.format(q=question, a=answer, what=what, schema=schema)}], json_mode=True)
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        return {'stated': False}


def close(a, b, rel=0.01):
    return a is not None and b is not None and abs(float(a) - float(b)) <= max(rel * abs(float(b)), 0.005)


def compare(expected, got):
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
                return 'correct' if close(float(p) / float(n), expected['value'] / expected['per_inr']) else 'wrong'
            return 'wrong' if got.get('pct') is not None else 'no_answer'
    v = got.get('pct') if u == 'points' else got.get('value')
    if v is None:
        return 'no_answer'
    return 'correct' if close(v, expected['value']) else 'wrong'


def expected_text(e):
    u, v = e['unit'], e['value']
    if u == 'inr':
        return f'₹{v:,}'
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
Text: {text}
Reply with JSON only: {{"claims": [{{"fact": one of the names above, "quote": the exact words from the text,
"value": number or true/false, "points": number or null, "per_inr": number or null, "pct": number or null}}]}}"""


def check_text(card_id, text, model=JUDGE):
    card = json.loads(FACTS.read_text())[card_id]
    raw = chat(model, [{'role': 'user', 'content': CLAIMS.format(card=card['name'], text=text)}], json_mode=True)
    try:
        claims = json.loads(raw).get('claims', [])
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
            v = compare(fact, got)
            row.update(verdict={'correct': 'supported', 'wrong': 'contradicted', 'no_answer': 'unverified'}[v],
                       truth=expected_text(fact), source=fact['url'], checked=fact['verified_at'])
        out.append(row)
    return {'card': card['name'], 'claims': out}

# ---------------------------------------------------------------- benchmark + report

def bench(models, limit=None, langs=None):
    qs = [json.loads(l) for l in QUESTIONS.read_text().splitlines()]
    if langs:
        qs = [q for q in qs if q['lang'] in langs]
    if limit:
        keep = sorted({q['card'] + q['kind'] for q in qs})[:limit]
        qs = [q for q in qs if q['card'] + q['kind'] in keep]
    done = set()
    if ANSWERS.exists():
        done = {(r['model'], r['id']) for r in map(json.loads, ANSWERS.read_text().splitlines())}
    ANSWERS.parent.mkdir(exist_ok=True)
    with ANSWERS.open('a') as out:
        for m in models:
            todo = [q for q in qs if (m, q['id']) not in done]
            for i, q in enumerate(todo, 1):
                a = ask(m, q['question'])
                got = extract(q['question'], a, q['expected']['unit'])
                r = {**q, 'model': m, 'answer': a, 'got': got, 'verdict': compare(q['expected'], got)}
                out.write(json.dumps(r, ensure_ascii=False) + '\n')
                out.flush()
                print(f"{m} {i}/{len(todo)} {q['lang']} {q['kind']:13} {r['verdict']}")


def report():
    rows = [json.loads(l) for l in ANSWERS.read_text().splitlines()]

    def table(key):
        agg = {}
        for r in rows:
            a = agg.setdefault((r['model'], r[key]), {'correct': 0, 'wrong': 0, 'no_answer': 0})
            a[r['verdict']] += 1
        return agg

    summary = {k: {f'{m}|{g}': v for (m, g), v in table(k).items()} for k in ('lang', 'kind')}
    (ROOT / 'results/summary.json').write_text(json.dumps(summary, indent=1) + '\n')
    lines = ['# CardTruth results', '', f'{len(rows)} graded answers. "Wrong" = the answer states a figure that '
             "differs from the bank's own page.", '']
    for key, title in (('lang', 'By language'), ('kind', 'By question type')):
        groups = sorted({g for _, g in table(key)})
        models = sorted({m for m, _ in table(key)})
        lines += [f'## {title}: % wrong (% no clear answer)', '', '| model | ' + ' | '.join(groups) + ' |',
                  '|---' * (len(groups) + 1) + '|']
        for m in models:
            cells = []
            for g in groups:
                a = table(key).get((m, g))
                n = sum(a.values()) if a else 0
                cells.append(f"{100 * a['wrong'] / n:.0f}% ({100 * a['no_answer'] / n:.0f}%)" if n else '-')
            lines.append(f'| {m} | ' + ' | '.join(cells) + ' |')
        lines.append('')
    (ROOT / 'results/report.md').write_text('\n'.join(lines))
    print('\n'.join(lines))


if __name__ == '__main__':
    cmd, args = (sys.argv[1:] or ['help'])[0], sys.argv[2:]
    opt = lambda name: args[args.index(name) + 1] if name in args else None
    if cmd == 'facts':
        build_facts(args[0])
    elif cmd == 'questions':
        build_questions()
    elif cmd == 'bench':
        bench((opt('--models') or JUDGE).split(','), int(opt('--limit') or 0) or None,
              opt('--langs') and opt('--langs').split(','))
    elif cmd == 'report':
        report()
    else:
        print(__doc__)
