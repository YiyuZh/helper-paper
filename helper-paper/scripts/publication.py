"""Publication tier of an arXiv paper from its author metadata (comment and journal reference).

Tiers, best first:

    0  top venue, main track or journal (TOP_VENUES below)
    1  other accepted or published work, or a Findings/demo/short track of a top venue
    2  workshop paper
    3  preprint: no acceptance stated, or the comment says it is only submitted

These are author statements on arXiv, not independent verification: say so when you report them,
and check the venue's own page before calling a paper peer reviewed. "Submitted to X", "under
review" and reviewer recommendations (ACL Rolling Review "recommends ... accepted") are not
acceptances. The tier is judged on the whole sentence, so "Foo Workshop (NeurIPS 2026)" is a
workshop. Add your field's flagship venues with config "top_venues" or --top-venue.

Used by find_papers.py. Run directly to classify comments:
    python publication.py "Accepted at ACL 2026 (main conference)"
"""
import re

# General AI/ML/NLP/IR venues commonly treated as top tier, plus two AI-and-law venues as an
# example of a field's own flagship venues. Prefer config "top_venues" over editing this list.
TOP_VENUES = (
    'NeurIPS', 'ICML', 'ICLR', 'ACL', 'EMNLP', 'NAACL', 'AAAI', 'IJCAI', 'KDD', 'SIGIR',
    'TheWebConf', 'The Web Conference', 'CVPR', 'ICCV', 'TACL', 'JMLR', 'TPAMI',
    'Transactions of the Association for Computational Linguistics',
    'Journal of Machine Learning Research', 'Transactions on Pattern Analysis and Machine Intelligence',
    'ICAIL', 'JURIX', 'Artificial Intelligence and Law',
)
_TOP = re.compile(r'(?<![A-Za-z])(' + '|'.join(re.escape(v) for v in TOP_VENUES) + r')(?![A-Za-z])', re.I)
_YEAR = re.compile(r'\b(?:19|20)\d\d\b')
_ACCEPT = re.compile(r'\baccepted\b|\bto appear\b|\bappear(?:s|ing)? in\b|\bpublished (?:in|at|by|as)\b'
                     r'|\bcamera[- ]ready\b|\bpresented at\b|\bproceedings of\b', re.I)
# A reviewer recommendation or a negation is not an acceptance, even though it contains "accepted".
_NOT_ACCEPTED = re.compile(r'\brecommend|\bnot (?:yet )?(?:been )?accepted\b', re.I)
_SUBMITTED = re.compile(r'\bsubmitted (?:to|for)\b|\bunder (?:review|submission)\b|\bin submission\b'
                        r'|\brejected\b|\bwithdrawn\b', re.I)
_WORKSHOP = re.compile(r'\bworkshop\b|\bco-located\b|\bNLLP\b', re.I)
_MINOR = re.compile(r'\bfindings\b|\bdemo(?:nstration)?s?\b|\bindustry track\b|\bstudent research\b'
                    r'|\bdoctoral consortium\b|\bextended abstract\b|\btiny paper\b|\bblue sky\b'
                    r'|\bshort paper\b|\blate[- ]breaking\b', re.I)
# The tier is judged on the whole sentence ("Foo Workshop (NeurIPS 2026)", "NeurIPS 2026, Workshop
# on X"); the shown venue is the shorter clause, without page counts after a comma or colon.
_SENTENCE_END = re.compile(r'[.;|]\s')
_CLAUSE_END = re.compile(r'[.;:,|]\s')
MAX_TEXT = 500
MAX_VENUE = 120

PREPRINT_STATUS = 'preprint; venue not independently verified'


def _clean(value):
    return ' '.join(str(value or '').split())[:MAX_TEXT]


def _span(text, pos, boundary):
    """The part of text around pos between two boundaries, bounded."""
    start = 0
    for match in boundary.finditer(text, 0, pos):
        start = match.end()
    end = boundary.search(text, pos)
    return text[start:end.start() if end else len(text)].strip(' .;:,|')[:MAX_VENUE]


def _top_venue(text):
    """'NeurIPS 2026' style name of the first top venue in text, or None."""
    match = _TOP.search(text)
    if not match:
        return None
    year = _YEAR.search(text, match.end(), match.end() + 40) or _YEAR.search(text, max(0, match.start() - 12), match.start())
    name = next(v for v in TOP_VENUES if v.lower() == match.group(1).lower())
    return name + (' ' + year.group(0) if year else '')


def _tier_for(text):
    if _WORKSHOP.search(text):
        return 2
    if _MINOR.search(text) or not _top_venue(text):
        return 1
    return 0


def classify(record):
    """Return {tier, venue, label, status, evidence, comment, journal_ref} for one arXiv record."""
    comment = _clean(record.get('comment'))
    journal_ref = _clean(record.get('journal_ref'))
    if journal_ref:
        tier = _tier_for(journal_ref)
        venue = (_top_venue(journal_ref) if tier == 0 else None) or journal_ref[:MAX_VENUE]
        return _result(tier, venue, 'journal_ref', comment, journal_ref)
    if comment and not _NOT_ACCEPTED.search(comment):
        accept = _ACCEPT.search(comment)
        evidence = 'comment'
        if not accept and not _SUBMITTED.search(comment):
            # Camera-ready uploads often name only the venue, e.g. "NeurIPS 2026 Evaluation and Dataset Track".
            accept = _TOP.search(comment)
            if accept and not _YEAR.search(comment, accept.end(), accept.end() + 40):
                accept = None
            evidence = 'comment_venue_name'
        if accept:
            sentence = _span(comment, accept.start(), _SENTENCE_END)
            clause = _span(comment, accept.start(), _CLAUSE_END)
            tier = _tier_for(sentence)
            marker = {1: _MINOR, 2: _WORKSHOP}.get(tier)
            if marker and marker.search(sentence) and not marker.search(clause):
                clause = sentence  # keep the word that lowered the tier visible
            venue = (_top_venue(sentence) if tier == 0 else None) or clause
            return _result(tier, venue, evidence, comment, journal_ref)
    submitted = bool(comment and (_SUBMITTED.search(comment) or _NOT_ACCEPTED.search(comment)))
    return _result(3, None, 'none', comment, journal_ref, submitted=submitted)


def _result(tier, venue, evidence, comment, journal_ref, submitted=False):
    if tier == 3:
        label = '预印本：作者注明投稿或评审中，尚未录用' if submitted else '预印本：arXiv 上没有注明录用'
        status = PREPRINT_STATUS
    else:
        kind = {0: '顶会/顶刊', 1: '已录用或发表', 2: '研讨会论文'}[tier]
        label = f'{kind}：{venue}（作者在 arXiv 注明，未独立核验）'
        if evidence == 'journal_ref':
            status = 'published per arXiv journal reference; not independently verified'
        elif tier == 2:
            status = 'workshop paper per arXiv author comment; not independently verified'
        else:
            status = 'accepted per arXiv author comment; not independently verified'
    return {'tier': tier, 'venue': venue, 'label': label, 'status': status, 'evidence': evidence,
            'comment': comment, 'journal_ref': journal_ref}


def with_extra_venues(names):
    """Extend the top-venue matcher with a field's own flagship venues (config or --top-venue)."""
    global TOP_VENUES, _TOP
    extra = tuple(n.strip() for n in (names or ()) if isinstance(n, str) and n.strip() and n.strip() not in TOP_VENUES)
    if extra:
        TOP_VENUES = TOP_VENUES + extra
        _TOP = re.compile(r'(?<![A-Za-z])(' + '|'.join(re.escape(v) for v in TOP_VENUES) + r')(?![A-Za-z])', re.I)


if __name__ == '__main__':
    import json
    import sys
    for text in sys.argv[1:] or ['Accepted at NeurIPS 2026']:
        print(json.dumps(classify({'comment': text}), ensure_ascii=False))
