"""Compare independent runs of the historical 2023 source model only."""
from html import escape
from allocation_checks import AllocationDataError, validate_destinations, validate_totals, apportion_whole_students

HISTORICAL_PRESETS = {
    'Historical option A': (
        'Licton Springs/Webster',
        'Monroe/Salmon Bay',
        'North Beach Elementary',
        'Broadview-Thomson',
        'Green Lake Elementary',
        'Decatur Elementary',
        'Sacajawea Elementary',
        'Cedar Park Elementary',
        'Laurelhurst Elementary',
        'Catharine Blaine K-8',
        'John Hay Elementary',
        'McGilvra Elementary',
        'Stevens Elementary',
        'TOPS/Seward',
        'Orca/Whitworth',
        'Graham Hill Elementary',
        'Dunlap Elementary',
        'Rainier View Elementary',
        'Lafayette Elementary',
        'Louisa Boren (STEM)',
        'Sanislo Elementary',
    ),
    'Historical option B': (
        'Licton Springs/Webster',
        'North Beach Elementary',
        'Broadview-Thomson',
        'Green Lake Elementary',
        'Decatur Elementary',
        'Cedar Park Elementary',
        'Laurelhurst Elementary',
        'Catharine Blaine K-8',
        'John Hay Elementary',
        'McGilvra Elementary',
        'Stevens Elementary',
        'Thurgood Marshall Elementary',
        'Orca/Whitworth',
        'Graham Hill Elementary',
        'Rainier View Elementary',
        'Louisa Boren (STEM)',
        'Sanislo Elementary',
    ),
}

def resolve_scenario(title, chosen, names, counts, weights, allocate):
    """Use the same allocator, destination guard and rounding as the main simulator."""
    chosen = set(chosen)
    unknown = sorted(chosen - set(names))
    if unknown:
        raise AllocationDataError('Scenario refers to absent schools: '+', '.join(unknown))
    closed = [i for i,name in enumerate(names) if name in chosen]
    validate_destinations(counts, weights, closed, names)
    raw = allocate(counts, weights, closed)
    totals = apportion_whole_students(counts, raw, closed, names)
    validate_totals(counts, raw, totals, closed)
    return {'title':title, 'closed':set(closed), 'counts':totals,
            'increases':[max(0, int(n-x)) for n,x in zip(totals,counts)]}

def compare_receivers(names, start, capacities, a, b):
    rows=[]
    for i,name in enumerate(names):
        if not (a['increases'][i] or b['increases'][i]):
            continue
        def cell(case):
            closed = i in case['closed']
            return {'count':case['counts'][i], 'gain':case['increases'][i], 'closed':closed,
                    'room':None if closed else capacities[i]-case['counts'][i]}
        rows.append({'name':name, 'start':start[i], 'capacity':capacities[i], 'a':cell(a), 'b':cell(b)})
    return sorted(rows, key=lambda r:(min(v['room'] for v in (r['a'],r['b']) if v['room'] is not None),r['name']))

def render_table(rows, title_a, title_b):
    # Semantic HTML preserves row and column headers for screen readers and long lists.
    def number(n): return f'{n:,.0f}'
    def cell(c):
        if c['closed']: return '<td>Closed in this scenario</td>'
        room = f"{number(-c['room'])} over" if c['room']<0 else 'At capacity' if c['room']==0 else f"{number(c['room'])} seats left"
        return f"<td><strong>{number(c['count'])} enrolled</strong><br>{room}<br><small>+{number(c['gain'])} received</small></td>"
    body=''.join(f'<tr><th scope="row">{escape(r["name"])}<br><small>{number(r["start"])} before · capacity {number(r["capacity"])}</small></th>{cell(r["a"])}{cell(r["b"])}</tr>' for r in rows)
    return ('<style>.sps-compare{max-height:29rem;overflow:auto;border:1px solid #8996a1}.sps-compare table{width:100%;table-layout:fixed;border-collapse:separate;border-spacing:0}.sps-compare th,.sps-compare td{white-space:normal;overflow-wrap:anywhere;text-align:left;vertical-align:top;padding:.4rem}.sps-compare thead th{position:sticky;top:0;background:var(--st-background-color, Canvas);z-index:1}.sps-compare small{font-weight:normal}</style>'
        '<div role="region" class="sps-compare" aria-label="Receiving schools comparison" tabindex="0"><table>'
        f'<thead><tr><th scope="col">Receiving school</th><th scope="col">A · {escape(title_a)}</th><th scope="col">B · {escape(title_b)}</th></tr></thead><tbody>{body}</tbody></table></div>')
