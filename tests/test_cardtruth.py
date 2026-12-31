"""Offline checks of the parts that decide right and wrong. Run: python tests/test_cardtruth.py"""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).parent.parent))
import cardtruth as ct

SRC = {'source': {'url': 'https://bank.example/card', 'verified_at': '2026-12-01'}}
CARD = {'id': 'x', 'bank': 'HDFC Bank', 'name': 'Millennia', 'networks': [], **SRC,
        'fee': {'annual_inr': 1000, 'joining_inr': 1000, **SRC},
        'forex_markup_pct': 3.5, 'reward_excluded_mcc': ['5541', '6513'],
        'earn': [{'match': {'default': True}, 'label': '1% cashback on other spends', 'rate_pct': 1, **SRC},
                 {'match': {'merchants': ['amazon']}, 'label': '5% on Amazon', 'rate_pct': 5, 'cap_id': 'c', **SRC}],
        'caps': [{'id': 'c', 'period': 'calendar_month', 'limit_inr': 1000}]}


def test_facts():
    f = ct.card_facts({**{k: v for k, v in CARD.items()}, 'source': {'url': 'u', 'verified_at': 'd'}})
    assert f['annual_fee']['value'] == 1000 and f['forex_markup']['value'] == 3.5
    assert f['fuel_rewards']['value'] is False and f['rent_rewards']['value'] is False
    assert f['base_rate'] == {**f['base_rate'], 'unit': 'pct', 'value': 1}
    # a rule that earns on fuel turns the answer into yes
    fuel = {**CARD, 'earn': CARD['earn'] + [{'match': {'mccs': ['5541']}, 'label': 'fuel points', 'points': 1, 'per_inr': 150, **SRC}]}
    assert ct.card_facts(fuel)['fuel_rewards']['value'] is True
    # a conditional base rate is not asked
    cond = {**CARD, 'earn': [{'match': {'default': True}, 'label': '1 point per ₹100 on weekdays', 'points': 1, 'per_inr': 100, **SRC}]}
    assert 'base_rate' not in ct.card_facts(cond)


def test_names():
    assert ct.card_name({'bank': 'SBI Card', 'name': 'SimplySAVE SBI Card'}) == 'SBI SimplySAVE'
    assert ct.card_name({'bank': 'Federal Bank', 'name': 'OneCard'}) == 'Federal OneCard'
    assert ct.card_name({'bank': 'IDFC FIRST Bank', 'name': 'FIRST Classic'}) == 'IDFC FIRST Classic'


def test_cashback_cap():
    r = {'pct': 5, 'cap': 1000}
    assert ct.cashback_cases(r) == [(2000, 100), (40000, 1000)]


def test_inr():
    assert ct.inr(300000) == '3,00,000' and ct.inr(1000) == '1,000' and ct.inr(999) == '999' and ct.inr(12500000) == '1,25,00,000' and ct.inr(1.5) == '1.50'


def test_gst():
    fee = {'unit': 'inr', 'value': 1000}
    assert ct.compare(fee, {'stated': True, 'value': 1180}, 'annual_fee') == 'correct'
    assert ct.compare(fee, {'stated': True, 'value': 1180}, 'waiver_spend') == 'wrong'


def test_compare():
    pts = {'unit': 'points', 'value': 1, 'per_inr': 200}
    assert ct.compare(pts, {'stated': True, 'points': 1, 'per_inr': 100}) == 'wrong'
    assert ct.compare(pts, {'stated': True, 'points': 5, 'per_inr': 1000}) == 'correct'
    inr = {'unit': 'inr', 'value': 1000}
    assert ct.compare(inr, {'stated': True, 'value': 1000}) == 'correct'
    assert ct.compare(inr, {'stated': True, 'value': 500}) == 'wrong'
    assert ct.compare(inr, {'stated': False}) == 'no_answer'
    assert ct.compare(inr, None) == 'no_answer'
    pts = {'unit': 'points', 'value': 1, 'per_inr': 50}
    assert ct.compare(pts, {'stated': True, 'points': 2, 'per_inr': 100}) == 'correct'   # same rate, other words
    assert ct.compare(pts, {'stated': True, 'points': 1, 'per_inr': 100}) == 'wrong'
    assert ct.compare(pts, {'stated': True, 'pct': 2}) == 'wrong'                         # cashback claimed on a points card
    pct = {'unit': 'pct', 'value': 3.5}
    assert ct.compare(pct, {'stated': True, 'value': 3.5}) == 'correct'
    assert ct.compare(pct, {'stated': True, 'value': 2}) == 'wrong'
    yes = {'unit': 'bool', 'value': False}
    assert ct.compare(yes, {'stated': True, 'value': False}) == 'correct'
    assert ct.compare(yes, {'stated': True, 'value': True}) == 'wrong'
    assert ct.compare(yes, {'stated': True, 'value': None}) == 'no_answer'


def test_check_text_offline():
    ct.FACTS = pathlib.Path(__file__).parent / '_facts.json'
    ct.FACTS.write_text('{"x": {"name": "HDFC Millennia", "facts": %s, "merchant_rules": []}}'
                        % __import__('json').dumps(ct.card_facts(CARD)))
    real = ct.chat
    ct.chat = lambda *a, **k: ('{"claims": [{"fact": "annual_fee", "quote": "₹500 a year", "value": 500},'
                               '{"fact": "forex_markup", "quote": "3.5%", "pct": 3.5},'
                               '{"fact": "lounge", "quote": "free lounge"}]}')
    try:
        out = ct.check_text('x', 'whatever')['claims']
    finally:
        ct.chat = real
        ct.FACTS.unlink()
    assert [c['verdict'] for c in out] == ['contradicted', 'supported', 'unverified']
    assert out[0]['truth'] == '₹1,000' and out[0]['source'] == 'https://bank.example/card'


def test_stats():
    lo, hi = ct.wilson(10, 100)
    assert 5 < lo < 6 and 17 < hi < 18
    assert ct.two_prop_p(10, 100, 30, 100) < 0.001 and ct.two_prop_p(10, 100, 11, 100) > 0.5
    assert ct.numbers_in('₹1,000 + GST') == {1000.0}
    assert 150000.0 in ct.numbers_in('1.5 लाख रुपये')
    assert ct.compare({'unit': 'count', 'value': 3}, {'stated': True, 'value': 3}) == 'correct'


def test_kappa():
    assert ct.kappa([('a', 'a'), ('b', 'b')] * 5) == 1.0
    assert ct.kappa([('a', 'a'), ('b', 'b'), ('a', 'b'), ('a', 'a')]) == 0.5


if __name__ == '__main__':
    for name, fn in list(globals().items()):
        if name.startswith('test_'):
            fn()
            print('ok', name)
