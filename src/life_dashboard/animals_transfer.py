"""Explicit PRP CSV folder import and ranked-view export; never rewrite sources."""
import csv
from decimal import Decimal
import os
from pathlib import Path
from tempfile import NamedTemporaryFile

from .animals_policy import CSV_FIELDS,DETAIL_FIELDS,METRICS

REPORTS={'combined_summary.csv','top_64_global.csv'}


def read_prp_folder(directory):
    root=Path(directory)
    if not root.is_dir():raise ValueError('Choose the original PRP animals folder containing group folders.')
    catalog=[]
    for group in sorted((p for p in root.iterdir() if p.is_dir()),key=lambda p:p.name.casefold()):
        paths=sorted((p for p in group.iterdir() if p.is_file() and p.suffix.casefold()=='.csv' and p.name.casefold() not in REPORTS),key=lambda p:p.name.casefold())
        if not paths:catalog.append((group.name,None,[]))
        for path in paths:
            with path.open(encoding='utf-8-sig',newline='') as stream:
                reader=csv.DictReader(stream);headers=reader.fieldnames or []
                required={'Name',*DETAIL_FIELDS,*METRICS}
                if len(set(headers))!=len(headers) or not required<=set(headers) or set(headers)-set(CSV_FIELDS):
                    raise ValueError(f'{group.name}/{path.name}: expected the original PRP profile and rating columns.')
                entries=[]
                for number,row in enumerate(reader,2):
                    if None in row or any(value is None for value in row.values()):
                        raise ValueError(f'{group.name}/{path.name}, row {number}: wrong number of CSV columns.')
                    entries.append((row['Name'],{key:row[key] for key in DETAIL_FIELDS},{key:row[key] for key in METRICS}))
                catalog.append((group.name,path.stem,entries))
    if not catalog:raise ValueError('No PRP group folders were found. Choose the animals folder, not a single group.')
    return catalog


def export_rankings(path,animals):
    path=Path(path)
    if path.suffix.casefold()!='.csv':path=path.with_name(path.name+'.csv')
    temporary=None
    try:
        with NamedTemporaryFile('w',encoding='utf-8-sig',newline='',dir=path.parent,prefix='.animals-export-',suffix='.tmp',delete=False) as stream:
            temporary=Path(stream.name);writer=csv.DictWriter(stream,fieldnames=CSV_FIELDS);writer.writeheader()
            for animal in animals:
                writer.writerow({'Name':animal.name,**animal.details,**animal.scores,
                    'Overall Score':f'{Decimal(animal.overall)/10000:.4f}',
                    'Source Group':animal.group_name,'Source Type':animal.type_name})
            stream.flush();os.fsync(stream.fileno())
        os.replace(temporary,path)
        return path
    finally:
        if temporary:temporary.unlink(missing_ok=True)
