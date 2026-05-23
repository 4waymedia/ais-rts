import json

data = json.load(open('data/extracted/symbols.json'))
print(f'Total symbols: {len(data)}')

types = {}
for s in data:
    t = s.get('symbol_type', 'unknown')
    types[t] = types.get(t, 0) + 1

print('By type:')
for t, c in sorted(types.items()):
    print(f'  {t}: {c}')

print()
# Show diverse samples
samples = [s for s in data if s['symbol_type'] in ('class', 'function', 'method', 'constant', 'nested_function')]
for s in samples[:8]:
    print(f"{s['symbol_type']:>15} | {s['qualified_name']:<55} | line {s['start_line']} | {s['file_id']}")