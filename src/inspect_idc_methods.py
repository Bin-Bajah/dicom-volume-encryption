from idc_index import IDCClient

client = IDCClient.client()

print("--- AVAILABLE QUERY METHODS ---")
for name in dir(client):
    if any(word in name.lower() for word in ("query", "sql", "series", "manifest")):
        print(name)

print("\n--- CLIENT TYPE ---")
print(type(client))
