import json

d = json.load(open('data/extracted/imports.json'))
print(f'Total imports: {len(d)}')

types = {}
for r in d:
    c = r.get('classification', 'unknown')
    types[c] = types.get(c, 0) + 1

print('By classification:')
for t, c in sorted(types.items()):
    print(f'  {t}: {c}')

print()
print('First 5 imports:')
for r in d[:5]:
    print(f"  {r['import_type']:>10} | {r['classification']:>15} | {r['imported_name']:<40} | {r['file_id']}")

# Check for risk flags
risks = [r for r in d if r.get('risk_flags')]
print(f'\nImports with risk flags: {len(risks)}')
for r in risks[:3]:
    print(f"  {r['imported_name']}: {r['risk_flags']}")

# Check dependencies
try:
    dep = json.load(open('data/extracted/dependency_usages.json'))
    print(f'\nDependency usages: {len(dep)}')
except:
    print('\nNo dependency_usages.json')

try:
    ext = json.load(open('data/extracted/external_dependencies.json'))
    print(f'External dependencies: {len(ext)} - {ext[:5] if ext else "none"}')
except:
    print('No external_dependencies.json')