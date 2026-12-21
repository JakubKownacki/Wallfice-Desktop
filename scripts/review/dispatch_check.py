"""Measure the first selected action. Side effects stop at the action boundary."""
from pathlib import Path
from unittest.mock import patch
from types import SimpleNamespace
import csv
import tempfile
import sys
from wallfice.ui import launchpad
from wallfice.ui.design import creation
from wallfice.office.lingua import preferences


def first_action(command,suffixes,temp):
    paths=[temp/f'{i}.{suffix.lower()}' for i,suffix in enumerate(suffixes)]
    for p in paths:p.touch()
    stub=SimpleNamespace(input=SimpleNamespace(text=lambda:command,clear=lambda:None),paths=paths,
                         store=SimpleNamespace(home=temp),run=lambda key,*args:key,
                         choose_ai=lambda:'AI',show_catalog=lambda:'katalog')
    with patch.object(creation,'create',side_effect=lambda parent,txt,key:'create-'+key), \
         patch.object(launchpad,'notice',return_value='stop'):
        return launchpad.Start.go(stub)


def check(inputs,output):
    with tempfile.TemporaryDirectory() as tmp,open(inputs,encoding='utf-8-sig') as source,open(output,'w',encoding='utf-8-sig',newline='') as dest:
        writer=csv.writer(dest)
        writer.writerow(['Polecenie','Załączniki','Pierwsza akcja','Języki napisów'])
        for i,(command,files) in enumerate(csv.reader(source),1):
            action=first_action(command,files.split(),Path(tmp))
            print(i,action,flush=True)
            writer.writerow([command,files,action,', '.join(preferences(command)[1]) if action=='captions' else ''])


if __name__=='__main__':check(*sys.argv[1:])
