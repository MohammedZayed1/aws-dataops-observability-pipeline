
import json
import gzip
import base64

with open("kinesis-records.json", "r") as file:
    response = json.load(file)

records = response.get("Records", [])

print(f"\nTotal records retrieved: {len(records)}")

for index, record in enumerate(records, 1):
    print(f"\n{'=' * 60}")
    print(f"RECORD {index}")
    print(f"{'=' * 60}")

    compressed_data = base64.b64decode(record["Data"])
    decoded_data = gzip.decompress(compressed_data)

    print(decoded_data.decode("utf-8"))

    print(f"\nArrival: {record['ApproximateArrivalTimestamp']}")
    print(f"Partition Key: {record['PartitionKey']}")
