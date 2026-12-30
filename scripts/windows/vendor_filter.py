"""Use the same runtime selection for extraction and web assembly."""
def include_member(name):
    parts=name.split('/')
    return not (parts[0]=='numpy' and
                (name=='numpy/conftest.py' or any(part in ('tests','test') for part in parts[:-1])))
