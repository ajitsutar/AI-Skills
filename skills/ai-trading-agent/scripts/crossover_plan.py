"""Build a dual-SMA research design from supplied parameters, even when no bar history is available."""
import argparse
import json
from math import isfinite
from pathlib import Path


def coverage_recovery_worksheet():
    """Return acquisition tasks and treatment rules. No observations are implied."""
    return {
        'public_record_acquisition': [
            {'record': 'Dated exchange holiday, early-close and exceptional-closure notices',
             'acquire': 'Save the official notices for the venue and years in scope. Build a timezone-aware session grid, recording early closes and each source vintage.'},
            {'record': 'Exchange listing, symbol-change and delisting notices, issuer merger terms, and historical index addition/removal notices when membership defines the study',
             'acquire': 'Collect the dated notices and effective times for each share class, including departed names. Map identifier eras. Mark unsupported dates unknown and seek a licensed point-in-time roster if the public sequence is incomplete.'},
            {'record': 'Original SEC filing and amendments, issuer distribution and split announcements',
             'acquire': 'Retrieve each filing by CIK and accession and retain its original and amended versions. Save dated issuer notices for terms, ex-date and payment. Keep effective, filing acceptance, first verified public availability and retrieval times separately.'},
            {'record': 'Dated official exchange daily trading summaries or historical bar files where the venue publishes them',
             'acquire': 'Check available dates, share class, open/close and volume fields, adjustment basis, corrections, timezone and reuse terms. Save the original file, retrieval time and hash. Record unavailable fields or dates.'}],
        'prospective_archive': 'At each decision, save the then-visible roster, original source responses, raw and adjusted price vintages and adjustment factors, synchronized quotes and spreads, provider receipt times and orders or paper fills. A later snapshot cannot establish what the host saw earlier.',
        'licensed_gaps': 'Check licensed point-in-time universes, inactive-security and delisting returns, historical bar vintages, or historical trades and quotes when public archives omit required evidence. Record requested date, instrument, field, rights and residual gaps before using a series.',
        'eligible_denominator': 'Start with dated membership and listing eras for every security including inactive names. Intersect each supported era with the reviewed session calendar. Count distinct required security-session pairs, count observed valid pairs separately and list unknown eras and evidenced exclusions. Report coverage per security, date and required field; zero eligible pairs has no percentage.',
        'missing_session': 'Keep expected sessions with missing or invalid bars in the denominator. Flag them and seek an independent matching source. Keep affected signals unavailable until the necessary consecutive window is observed; flag missing next-open fills and apply the frozen delay or skip rule. Never fill a halt or invent a price.',
        'revision_treatment': 'Keep every original version with its raw hash, retrieval and first verified availability. Use only the vintage available by the decision cutoff. Track amendments or price corrections as later versions and report a separately labeled revised-history sensitivity.',
        'receipts': 'For each requested record retain source location or accession, identity/share class, requested dates and fields, retrieval time, availability evidence, basis, rights, hash, verified coverage, unresolved gaps and next acquisition step. Leave all unobserved fields unknown.'}


def design(fast, slow, fee_bps_per_side, warmup_bars=0, delay_bars=0):
    if any(type(n) is not int for n in (fast,slow,warmup_bars,delay_bars)) or not 0<fast<slow or min(warmup_bars,delay_bars)<0:
        raise ValueError('Supply ordered positive windows and nonnegative observed warm-up and delay counts')
    if type(fee_bps_per_side) not in (int,float) or not isfinite(fee_bps_per_side) or fee_bps_per_side<0:
        raise ValueError('Specify a finite, nonnegative fee in basis points per traded side')
    first=max(1,slow+1-warmup_bars)
    return {
        'bar_numbering':'One-based evaluation bars. Signals generated during verified warm-up are outside this design.',
        'fast':fast,'slow':slow,'verified_warmup_bars':warmup_bars,'initial_signal_policy':'cross_only',
        'first_possible_evaluation_signal_close':first,'first_possible_evaluation_fill_open':first+1+delay_bars,
        'delay_bars':delay_bars,'fee_bps_per_side':fee_bps_per_side,
        'signal_basis':'A transition requires two consecutive defined spreads across completed closes; verify the tie rule.',
        'fill_basis':'Schedule only at a subsequent supplied tradable open and record missed or delayed fills under the prespecified rule.',
        'coverage_recovery_worksheet': coverage_recovery_worksheet(),
        'coverage_requirements':{
            'universe':'Historical membership, identifier changes, exclusions, delistings, historical constituents and denominator at each decision.',
            'bars':'Session calendar and missing sessions, OHLC vintage, actual availability, corporate actions and adjustment basis.',
            'execution':'Executable open or unavailable fill, contemporaneous spreads, liquidity and capacity, fees and impact; identify modeled or licensed series.',
            'custody':'Distinguish reconstructible, licensed and prospective-only observations; record retrieval/availability, provider rights, hashes and missing coverage.'},
        'validation':['Freeze variants, signal/exit rules, chronology, missingness treatment, costs and benchmark before examining the held-out interval.',
                      'Fit or select only in the training interval. Run the locked rules on untouched later history and record net exposure, costs and drawdowns.',
                      'Keep forward paper observations separately, with the actual contemporaneous opportunity set and unavailable fills.'],
        'performance_calculated':False}


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('parameters',type=Path)
    print(json.dumps(design(**json.loads(parser.parse_args().parameters.read_bytes())),indent=2))
