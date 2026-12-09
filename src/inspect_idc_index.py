from idc_index import IDCClient

client = IDCClient.client()

print("IDC version:", client.get_idc_version())
print("\n--- AVAILABLE METADATA FIELDS ---")

schema = client.get_index_schema("index")

for column in schema["columns"]:
    print(column["name"], "|", column.get("type", ""))
