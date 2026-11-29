"""Describe observed win frequency and sampled profit separately for a supplied trade history."""
import argparse
from decimal import Decimal
from hashlib import sha256
import json
from pathlib import Path

from planning_alignment import trade_history_costs
from quant_common import require


def evaluate(source, role):
    require(isinstance(source, dict) and role in {'supplied_observation','hypothetical_scenario','user_assumption'},
            'SUPPLY_SOURCE_AND_ROLE')
    require(source.get('role',role) == role, 'SOURCE_ROLE_CONFLICT')
    trades = source['trades']
    require(isinstance(trades, list) and all(isinstance(row, dict) for row in trades), 'SUPPLY_TRADE_ROWS')
    if not trades:
        return dict(trade_count=0, gross=None, net=None, scalability=None,
                    limitation='An empty sample establishes neither frequency nor profit.')
    keys = {'gross_pnl', 'net_pnl'}
    supplied = {tuple(sorted(keys.intersection(row))) for row in trades}
    require(len(supplied) == 1 and len(next(iter(supplied))) == 1, 'SUPPLY_ONE_CONSISTENT_LABELED_PNL_BASIS')
    field, = next(iter(supplied))
    rows = []
    for row in trades:
        require('pnl' not in row, 'AMBIGUOUS_PNL_FIELDS')
        require(row.get('currency',source['currency']) == source['currency'], 'SOURCE_CURRENCY_CONFLICT')
        rows.append(dict(id=row['id'], pnl=str(row[field]), fees=str(row['fees']), slippage=str(row['slippage'])))
    basis = 'gross_before_costs' if field == 'gross_pnl' else 'net_after_costs'
    require(source.get('pnl_basis',basis) == basis, 'SOURCE_PNL_BASIS_CONFLICT')
    calculated = trade_history_costs(dict(currency=source['currency'], trades=rows, role=role, pnl_basis=basis))
    result = dict(trade_count=len(rows), currency=source['currency'], input_basis=basis,
                  input_role=role, scalability=None,
                  limitation='A sample can establish its own trade frequency and total P&L. Capacity and predictive performance require independent evidence.')
    for key in ('gross','net'):
        group = calculated[key]
        result[key] = dict(winning_trades=group['wins'], denominator=len(rows),
                           majority_positive=group['wins']*2 > len(rows),
                           total_pnl=group['total'], sample_profitable=Decimal(group['total']) > 0)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('input', type=Path)
    parser.add_argument('--role', choices=('supplied_observation','hypothetical_scenario','user_assumption'), required=True)
    args = parser.parse_args()
    raw = args.input.read_bytes()
    result = evaluate(json.loads(raw, parse_float=Decimal),args.role)
    result['source_sha256'] = sha256(raw).hexdigest()
    print(json.dumps(result,indent=2))


if __name__ == '__main__':
    main()
