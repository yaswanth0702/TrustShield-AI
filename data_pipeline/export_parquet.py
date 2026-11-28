"""Optional batched Parquet conversion. Requires pyarrow installed in an isolated environment."""
import argparse
import json
import os
from pathlib import Path
import tempfile
from .acquire import digest

def main():
    p=argparse.ArgumentParser()
    p.add_argument("prepared_dir",type=Path)
    a=p.parse_args()
    try:import pyarrow as pa;import pyarrow.parquet as pq
    except ImportError:raise SystemExit("Optional export requires pyarrow; JSONL does not.")
    manifest=json.loads((a.prepared_dir/"manifest.json").read_text())
    os.umask(0o077)
    for split in ("train","validation","test"):
        source=a.prepared_dir/(split+".jsonl")
        if digest(source)!=manifest["files"][source.name]:raise ValueError("Source checksum mismatch")
        dest=source.with_suffix(".parquet")
        if dest.exists():raise FileExistsError(dest)
        with tempfile.TemporaryDirectory(dir=a.prepared_dir) as temp:
            staged=Path(temp)/"export.parquet"
            writer=None;batch=[]
            try:
                with source.open(encoding="utf-8") as f:
                    for line in f:
                        batch.append(json.loads(line))
                        if len(batch)==4096:
                            table=pa.Table.from_pylist(batch)
                            if writer is None:writer=pq.ParquetWriter(staged,table.schema,compression="zstd")
                            writer.write_table(table);batch=[]
                if batch:
                    table=pa.Table.from_pylist(batch)
                    if writer is None:writer=pq.ParquetWriter(staged,table.schema,compression="zstd")
                    writer.write_table(table)
            finally:
                if writer is not None:writer.close()
            if writer is None:raise ValueError("Empty split")
            staged.rename(dest)
        print(split,digest(dest))
if __name__=="__main__":main()
