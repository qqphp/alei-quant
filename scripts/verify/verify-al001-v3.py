"""本地真实回测：同日原始收盘、零滑点、冻结重算及旧版本兼容。"""
from datetime import datetime
import importlib.util
import json
from pathlib import Path
from zoneinfo import ZoneInfo

from stockapp import plugins
from stockapp.config import ROOT
from stockapp.market import price_series

spec = importlib.util.spec_from_file_location("v2_checks", Path(__file__).with_name("verify-al001-v2.py"))
v2 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(v2)
api, wait, chart = v2.api, v2.wait, v2.chart
RECEIPT = ROOT / "runtime/al001-v3-runs.json"


def main():
    state = json.loads(RECEIPT.read_text('utf-8')) if RECEIPT.exists() else dict(runs={}, replays={}, legacy_replays={})

    def save():
        RECEIPT.write_text(json.dumps(state, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')

    models = {key: api('/strategies/install', {'path': str(ROOT/'strategies'/key)})
              for key in ('alei_red_change', 'alei_green_change')}
    for model in api('/strategies'):
        if model['id'] in models:
            enabled = model['version'] == '3.0.0' and model['digest'] == models[model['id']]['digest']
            if model['enabled'] != enabled:
                api(f"/strategies/{model['id']}/{model['version']}/{model['digest']}?enabled={str(enabled).lower()}", method='PATCH')
    for key, model in models.items():
        if key not in state['runs']:
            config = dict(strategy_id=key, strategy_version=model['version'], strategy_digest=model['digest'],
                          codes=[v2.CODE], start=v2.START, end=v2.END, parameters={'exposure': .95}, slippage=.08)
            state['runs'][key] = api('/backtests', config)['job_id']
            save()
    originals = {key: wait(identity) for key, identity in state['runs'].items()}
    for key, report in originals.items():
        manifest = report['manifest']
        assert manifest['engine_version'] == 'cash-ledger-0.15.0'
        assert manifest['al001_formula'] == 'reconstructed'
        assert manifest['execution_timing'] == 'same_close' and manifest['config']['slippage'] == 0
        assert manifest['strategy']['version'] == '3.0.0'
        if key not in state['replays']:
            state['replays'][key] = api(f"/backtests/{report['id']}/replay", {})['job_id']
            save()
    old1 = json.loads((ROOT/'runtime/rvc001-v1.1-runs.json').read_text('utf-8'))
    old2 = json.loads((ROOT/'runtime/rvc001-v2-runs.json').read_text('utf-8'))
    legacy_ids = {**{f'v2-{k}': v for k, v in old2['runs'].items()},
                  **{f'v1.1-{k}': v for k, v in old1['runs'].items()},
                  **{f'v1.0-{k}': v for k, v in old1['old_rvc_originals'].items()}, 'classic': old1['classic_original']}
    for key, identity in legacy_ids.items():
        if key not in state['legacy_replays']:
            state['legacy_replays'][key] = api(f'/backtests/{identity}/replay', {})['job_id']
            save()
    print(json.dumps(state), flush=True)
    version = next(iter(originals.values()))['manifest']['data_version']
    values = chart(v2.CODE, version)
    previous = json.loads((ROOT/'runtime/rvc001-v2-chart-inputs.json').read_text('utf-8'))
    assert [(b['date'], b['al001']) for b in values['data']] == [(b['date'], b.get('al001', b.get('rvc001'))) for b in previous['data']]
    by_date = {b['date']: b for b in values['data']}
    for day, target in v2.TARGETS.items():
        assert [round(by_date[day]['al001'][f], 2) for f in ('up', 'down', 'up1', 'down1')] == target
    assert len(values['data']) == 72
    assert sum(b['al001']['buy'] + b['al001']['sell'] for b in values['data']) == 7
    raw = {b['date']: b for b in price_series(v2.CODE, version=version, end=v2.END)}
    reports = []
    for key, report in originals.items():
        replay = wait(state['replays'][key])
        assert report['manifest'] == replay['manifest'] and report['result'] == replay['result']
        assert api(f"/backtests/{report['id']}/export")['result'] == report['result']
        expected, target, held = set(), 0, 0
        exits = ('pink', 'green') if key == 'alei_red_change' else ('green',)
        for bar in values['data']:
            signal, before = bar['al001'], target
            target = (0 if signal['state'] in exits else before) if before else (.95 if signal['buy'] else 0)
            if target != before and (target or held):
                expected.add((bar['date'], 'buy' if target else 'sell'))
            for trade in report['result']['trades']:
                if trade['date'] == bar['date']:
                    held += trade['quantity'] * (1 if trade['side'] == 'buy' else -1)
        assert {(o['signal_date'], o['side']) for o in report['result']['orders']} == expected
        for order in report['result']['orders']:
            assert order['execution_date'] == order['signal_date']
        for trade in report['result']['trades']:
            assert trade['date'] == trade['signal_date']
            assert trade['price'] == raw[trade['date']]['close']
        archive = report['manifest']['engine_source']
        assert plugins.digest_directory(Path(archive['package'])/'stockapp') == archive['digest']
        assert plugins.digest_directory(ROOT/'backend/stockapp') == archive['digest'], '当前源码已改变，请另建本地回执验证最终源码'
        reports.append(dict(strategy=key, run_id=report['id'], replay_id=replay['id'],
                            trades=len(report['result']['trades']), same_day_raw_close=True,
                            effective_slippage=0, frozen_replay_and_export_equal=True,
                            metrics=report['result']['metrics']))
    legacy = []
    for key, identity in legacy_ids.items():
        original, replay = api(f'/backtests/{identity}'), wait(state['legacy_replays'][key])
        assert original['manifest'] == replay['manifest'] and original['result'] == replay['result']
        legacy.append(dict(key=key, run_id=identity, replay_id=replay['id'], manifest_and_result_equal=True))
    (ROOT/'runtime/al001-v3-chart-inputs.json').write_text(json.dumps(values, ensure_ascii=False), encoding='utf-8')
    proof = dict(checked_at=datetime.now(ZoneInfo('Asia/Shanghai')).isoformat(), data_version=version,
                 engine_version='cash-ledger-0.15.0', strategy_version='3.0.0', target_values_matched=20,
                 screenshot_colors_unchanged=72, indicator_fields_unchanged=True, formula_arrows=7,
                 reports=reports, legacy=legacy, models=models)
    (ROOT/'docs/verification-al001-v3.json').write_text(json.dumps(proof, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    print(json.dumps(proof, ensure_ascii=False, indent=2), flush=True)


if __name__ == '__main__':
    main()
