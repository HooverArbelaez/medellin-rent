from probe import agencies
from parse import extract
for mod in agencies:
    try:
        rows=[extract(d) for d in mod.collect()]
        print(mod.name,'Agency matches',sum(r is not None for r in rows))
    except Exception as exc:
        import traceback
        print(mod.name,'Agency unavailable',type(exc).__name__,[(f.name,f.lineno) for f in traceback.extract_tb(exc.__traceback__) if '/sources/' in f.filename])
