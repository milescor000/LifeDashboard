"""Validated offline verse catalog extracted from the repository's source PDF."""
from dataclasses import dataclass
from functools import lru_cache
import gzip
from importlib.resources import files
import json

from .calendar_store import StoreError


@dataclass(frozen=True)
class Verse:
    ordinal: int
    book: str
    chapter: int
    verse: int
    text: str
    source_page: int

    @property
    def reference(self):
        return f'{self.book} {self.chapter}:{self.verse}'


@lru_cache(maxsize=1)
def catalog():
    data=json.loads(gzip.decompress(files('life_dashboard').joinpath('data/book_of_mormon.json.gz').read_bytes()))
    verses=tuple(Verse(**row) for row in data['verses'])
    if data['format']!=1 or len(verses)!=6604 or [v.ordinal for v in verses]!=list(range(1,6605)):
        raise StoreError('The bundled Scripture verse catalog is incomplete.')
    for book in data['books']:
        rows=[v for v in verses if v.book==book['name']]
        if len(rows)!=book['verses'] or sorted({v.chapter for v in rows})!=list(range(1,book['chapters']+1)):
            raise StoreError('The bundled Scripture chapter catalog is incomplete.')
        for chapter in range(1,book['chapters']+1):
            numbers=[v.verse for v in rows if v.chapter==chapter]
            if numbers!=list(range(1,len(numbers)+1)):
                raise StoreError('The bundled Scripture verse sequence is incomplete.')
    return verses


def books():
    return tuple(dict.fromkeys(verse.book for verse in catalog()))
