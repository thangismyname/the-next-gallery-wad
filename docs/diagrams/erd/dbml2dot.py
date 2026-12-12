"""schema.dbml -> two Graphviz files: erd-overview.dot (domain level) and erd-full.dot (columns)."""
import re, sys, html
src = open(sys.argv[1]).read()
out = sys.argv[2]

tables = {}  # name -> [(col, type, attrs)]
for m in re.finditer(r'^Table (\w+) \{\n(.*?)^\}', src, re.S | re.M):
    cols = []
    for line in m.group(2).splitlines():
        c = re.match(r'\s+(\w+) "([^"]+)"(?: \[(.*)\])?', line)
        if c: cols.append((c.group(1), c.group(2), c.group(3) or ""))
    tables[m.group(1)] = cols
refs = re.findall(r'^Ref: (\w+)\.(\w+) > (\w+)\.(\w+)', src, re.M)
groups = []  # (name, color, [tables])
for m in re.finditer(r'^TableGroup "([^"]+)" \[color: (#\w+)\] \{\n(.*?)^\}', src, re.S | re.M):
    groups.append((m.group(1), m.group(2), m.group(3).split()))
group_of = {t: g for g, _, ts in groups for t in ts}
assert set(group_of) == set(tables), set(tables) ^ set(group_of)
fks = {(t, c) for t, c, _, _ in refs}
e = html.escape
HEAD = 'graph [rankdir=LR, splines=true, nodesep=0.35, ranksep=0.9, fontname="Helvetica", bgcolor="white", pad=0.3];\nnode [shape=plain, fontname="Helvetica"];\nedge [color="#555555", arrowsize=0.7, fontname="Helvetica", fontsize=11];\n'

# ---- overview: one node per domain, edges = FK references between domains
lines = ["digraph erd {", HEAD]
for i, (g, color, ts) in enumerate(groups):
    rows = "".join(f'<tr><td align="left" port="{t}">{t}</td></tr>' for t in ts)
    lines.append(f'g{i} [label=<<table border="1" cellborder="0" cellspacing="0" cellpadding="5" color="{color}">'
                 f'<tr><td bgcolor="{color}"><font color="white"><b>{e(g)}</b></font></td></tr>{rows}</table>>];')
gi = {g: i for i, (g, _, _) in enumerate(groups)}
count = {}
for t, _, rt, _ in refs:
    a, b = group_of[t], group_of[rt]
    if a != b: count[(a, b)] = count.get((a, b), 0) + 1
for (a, b), n in sorted(count.items()):
    lines.append(f'g{gi[a]} -> g{gi[b]} [label="{n} FK", arrowhead=crow, dir=back];' if False else
                 f'g{gi[b]} -> g{gi[a]} [arrowhead=crow, label=" {n} FK "];')
lines.append("}")
open(f"{out}/erd-overview.dot", "w").write("\n".join(lines))

# ---- full: every table with its columns, clustered by domain
lines = ["digraph erd {", HEAD.replace("ranksep=0.9", "ranksep=1.4"), "compound=true;"]
for i, (g, color, ts) in enumerate(groups):
    lines.append(f'subgraph cluster_{i} {{ label=<<b>{e(g)}</b>>; color="{color}"; style="rounded"; fontcolor="{color}"; fontsize=18;')
    for t in ts:
        rows = []
        for c, typ, attrs in tables[t]:
            key = "PK" if "pk" in attrs else ("FK" if (t, c) in fks else "")
            rows.append(f'<tr><td align="left" port="{c}">{'<font color="#888888">'+key+'</font>' if key else ' '}</td>'
                        f'<td align="left">{"<b>"+c+"</b>" if key=="PK" else c}</td>'
                        f'<td align="left"><font color="#666666">{e(typ)}</font></td></tr>')
        lines.append(f'{t} [label=<<table border="1" cellborder="0" cellspacing="0" cellpadding="3" color="{color}">'
                     f'<tr><td colspan="3" bgcolor="{color}"><font color="white"><b>{t}</b></font></td></tr>{"".join(rows)}</table>>];')
    lines.append("}")
for t, c, rt, rc in refs:
    lines.append(f'{rt}:{rc} -> {t}:{c} [arrowhead=crow, arrowtail=tee, dir=both];')
lines.append("}")
open(f"{out}/erd-full.dot", "w").write("\n".join(lines))
print(len(tables), "tables,", len(refs), "refs")

# ---- per-domain: the domain's tables with columns + referenced outside tables as header-only boxes
for i, (g, color, ts) in enumerate(groups):
    mine = set(ts)
    rel = [r for r in refs if r[0] in mine]  # outgoing FKs only; incoming ones appear in their own domain
    outside = sorted({x for t, _, rt, _ in rel for x in (t, rt)} - mine)
    lines = ["digraph erd {", HEAD.replace("rankdir=LR", "rankdir=LR"), ]
    for t in ts:
        rows = []
        for c, typ, attrs in tables[t]:
            key = "PK" if "pk" in attrs else ("FK" if (t, c) in fks else "")
            rows.append(f'<tr><td align="left" port="{c}">{'<font color="#888888">'+key+"</font>" if key else " "}</td>'
                        f'<td align="left">{"<b>"+c+"</b>" if key=="PK" else c}</td>'
                        f'<td align="left"><font color="#666666">{e(typ)}</font></td></tr>')
        lines.append(f'{t} [label=<<table border="1" cellborder="0" cellspacing="0" cellpadding="3" color="{color}">'
                     f'<tr><td colspan="3" bgcolor="{color}"><font color="white"><b>{t}</b></font></td></tr>{"".join(rows)}</table>>];')
    for t in outside:
        oc = next(c for gg, c, tt in groups if t in tt)
        lines.append(f'{t} [label=<<table border="1" cellborder="0" cellspacing="0" cellpadding="4" color="{oc}" style="dashed">'
                     f'<tr><td><font color="{oc}"><b>{t}</b></font></td></tr></table>>];')
    for t, c, rt, rc in rel:
        a = f"{rt}:{rc}" if rt in mine else rt
        b = f"{t}:{c}" if t in mine else t
        lines.append(f'{a} -> {b} [arrowhead=crow, arrowtail=tee, dir=both];')
    lines.append("}")
    open(f"{out}/erd-{i+1}.dot", "w").write("\n".join(lines))
