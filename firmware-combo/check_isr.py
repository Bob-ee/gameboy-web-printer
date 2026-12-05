"""Walks the call graph from the Game Boy clock interrupt handler and checks
every function it can reach lives in RAM (IRAM 0x4008xxxx-0x4009xxxx) or ROM
(0x4000xxxx-0x4006xxxx), never in flash (0x400Dxxxx+)."""
import re, subprocess, sys
objdump, elf = sys.argv[1], sys.argv[2]
dis = subprocess.run([objdump, '-d', '-C', elf], capture_output=True, text=True).stdout
funcs = {}
cur = None
for line in dis.splitlines():
    m = re.match(r'^([0-9a-f]{8}) <(.+)>:$', line)
    if m:
        cur = m.group(2); funcs[cur] = {'addr': int(m.group(1), 16), 'calls': set(), 'indirect': 0}
        continue
    if cur is None: continue
    m = re.search(r'\t(call[048]|j|jx|callx[048]|b\w+)\s+(.*)$', line)
    if not m: continue
    op, arg = m.group(1), m.group(2)
    if op.startswith('callx'):
        funcs[cur]['indirect'] += 1
    elif op.startswith('call'):
        t = re.search(r'<(.+?)(\+0x[0-9a-f]+)?>', arg)
        if t: funcs[cur]['calls'].add(t.group(1))
        else: funcs[cur]['calls'].add('addr:' + arg.split()[0])
    elif op == 'j':
        t = re.search(r'<(.+?)(\+0x[0-9a-f]+)?>', arg)
        if t and t.group(1) != cur: funcs[cur]['calls'].add(t.group(1))
def where(a):
    if 0x40080000 <= a < 0x400A0000: return 'IRAM'
    if 0x40000000 <= a < 0x40070000: return 'ROM'
    return 'FLASH'
root = [f for f in funcs if 'onGbClock' in f]
assert len(root) == 1, root
seen, todo, bad = set(), [root[0]], 0
while todo:
    f = todo.pop()
    if f in seen: continue
    seen.add(f)
    if f.startswith('addr:'):
        a = int(f[5:], 16); w = where(a); print(f'{w:5} {a:08x} (no symbol)'); bad += w == 'FLASH'; continue
    if f not in funcs:
        print(f'?     {f} (not disassembled)'); continue
    w = where(funcs[f]['addr'])
    print(f"{w:5} {funcs[f]['addr']:08x} {f}" + (f"  [{funcs[f]['indirect']} indirect calls]" if funcs[f]['indirect'] else ''))
    bad += w == 'FLASH'
    if w != 'ROM': todo.extend(funcs[f]['calls'])
print('RESULT:', 'ok, nothing in flash' if not bad else f'{bad} FUNCTIONS IN FLASH')
sys.exit(1 if bad else 0)
