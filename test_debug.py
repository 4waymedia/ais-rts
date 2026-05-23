import kuzu

db = kuzu.Database('data/graph/ais_rts.kuzudb')
conn = kuzu.Connection(db)

# Check Folder nodes
result = conn.execute('MATCH (f:Folder) RETURN f.id')
print('Folder IDs:')
while result.has_next():
    row = result.get_next()
    print(f'  {row}')

print()

# Check File nodes
result = conn.execute('MATCH (f:File) RETURN f.id LIMIT 5')
print('File IDs (first 5):')
while result.has_next():
    row = result.get_next()
    print(f'  {row}')

print()

# Check BELONGS_TO relationships
result = conn.execute('MATCH (f:File)-[r:BELONGS_TO]->(d:Folder) RETURN f.id, d.id LIMIT 5')
print('BELONGS_TO relationships:')
count = 0
while result.has_next():
    row = result.get_next()
    print(f'  {row}')
    count += 1
print(f'  Total: {count}')