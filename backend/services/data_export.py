"""Large downloads with bounded memory (W3 performance).

The Art. 15/20 data export and the invoice PDF archive used to be built
whole in memory: every table loaded, the lot turned into one JSON string,
that string zipped into a BytesIO and the BytesIO copied into the response.
A working business's export held its data three or four times over at
once, on a serverless instance with a fixed memory ceiling.

Now:

* rows come from the database a chunk at a time, through a SQL cursor
  (DECLARE/FETCH, no named prepared statement; repositories/privacy.iter_export);
* each chunk is written straight into the ZIP entry as JSON text, in the
  exact layout `json.dumps(payload, indent=2)` produced before, so the file a
  user receives is byte for byte what the old code made;
* the ZIP is written into a spooled temporary file that stays in memory up
  to SPOOL_MAX bytes and moves to the instance's temp directory beyond it;
* the response streams that file out in STREAM_CHUNK pieces and closes it
  at the end.

Peak memory is one chunk of rows plus the spool threshold, whatever the size
of the business.

Why no background job with a status row and polling: the export is one
read-only snapshot that finishes within a single request (seconds on the
synthetic 10 000-job business in PERFORMANCE.md), and keeping the
finished file for a later download would need storage outside the instance,
which nothing else here uses yet. If exports ever approach the function's
time limit, that is the next step; the writer below can then run in the job
unchanged.
"""
from __future__ import annotations

import json
import tempfile
import zipfile
from typing import Any, AsyncIterator, Iterable

SPOOL_MAX = 8 * 1024 * 1024
STREAM_CHUNK = 64 * 1024


def spool():
    """A file for a ZIP that is mostly small and sometimes large."""
    return tempfile.SpooledTemporaryFile(max_size=SPOOL_MAX, mode="w+b")


async def stream_file(f, chunk: int = STREAM_CHUNK) -> AsyncIterator[bytes]:
    """The file from the start, in pieces; closed (and deleted) at the end,
    or when the client goes away."""
    try:
        f.seek(0)
        while True:
            piece = f.read(chunk)
            if not piece:
                return
            yield piece
    finally:
        f.close()


def _dump(value: Any, depth: int) -> str:
    """`value` as json.dumps(..., indent=2) writes it when nested `depth`
    levels deep: the first line unindented, the rest shifted."""
    text = json.dumps(value, default=str, indent=2, ensure_ascii=False)
    return text.replace("\n", "\n" + "  " * depth)


class _Writer:
    """Text into the binary stream in pieces of about FLUSH_AT bytes: one
    compressor call per piece rather than per row."""
    FLUSH_AT = 256 * 1024

    def __init__(self, out):
        self.out = out
        self.parts: list[str] = []
        self.size = 0

    def write(self, text: str) -> None:
        self.parts.append(text)
        self.size += len(text)
        if self.size >= self.FLUSH_AT:
            self.flush()

    def flush(self) -> None:
        if self.parts:
            self.out.write("".join(self.parts).encode("utf-8"))
        self.parts, self.size = [], 0


async def write_export_json(out, meta: dict, sections: AsyncIterator[tuple[str, list]],
                            single: Iterable[str] = ()) -> dict[str, int]:
    """Write `{**meta, "data": {...}}` to the binary stream `out`, exactly as
    json.dumps(payload, default=str, indent=2, ensure_ascii=False) would,
    from `sections` yielding (name, rows) in order (a name's chunks one
    after another). A name in `single` becomes its first row, or stays `[]`
    when it has none. Returns the row count of every section."""
    w = _Writer(out)
    single = set(single)
    w.write("{")
    for key, value in meta.items():
        w.write(f"\n  {json.dumps(key, ensure_ascii=False)}: {_dump(value, 1)},")
    w.write('\n  "data": {')

    counts: dict[str, int] = {}
    current = None      # the open section
    open_list = False   # whether "[" has been written for it
    first_data = True

    def close() -> None:
        if current is None:
            return
        if open_list:
            w.write("\n    ]")
        elif current in single and counts[current] == 0:
            w.write("[]")
        elif current not in single:
            w.write("[]")

    async for name, rows in sections:
        if name != current:
            close()
            current, open_list = name, False
            counts.setdefault(name, 0)
            w.write("" if first_data else ",")
            first_data = False
            w.write(f"\n    {json.dumps(name, ensure_ascii=False)}: ")
        if name in single:
            if counts[name] == 0 and rows:
                w.write(_dump(rows[0], 2))
            counts[name] += len(rows)
            continue
        for row in rows:
            w.write("[" if not open_list else ",")
            open_list = True
            w.write("\n      " + _dump(row, 3))
            counts[name] += 1
    close()
    w.write("\n  }" if not first_data else "}")
    w.write("\n}")
    w.flush()
    return counts


async def write_data_export(z: zipfile.ZipFile, meta: dict,
                            sections: AsyncIterator[tuple[str, list]],
                            single: Iterable[str] = ()) -> dict[str, int]:
    """daten.json into the open archive, streamed; returns the row counts."""
    info = zipfile.ZipInfo("daten.json")
    info.compress_type = zipfile.ZIP_DEFLATED
    with z.open(info, "w", force_zip64=True) as out:
        return await write_export_json(out, meta, sections, single)
