"""Local A1 references, sparse range aggregation and Polish spreadsheet operations."""
from decimal import Decimal, ROUND_HALF_UP, ROUND_CEILING, ROUND_FLOOR
import math,re,random,statistics
from openpyxl.utils import get_column_letter,range_boundaries
from openpyxl.utils.datetime import from_excel
from .formula import Area,CalcError,Unsupported,numeric

def bounds(calc,sheet,ref,depth=0):
    if depth>8:raise Unsupported('#NAME?')
    b=calc.book
    if '!' in ref:
        name,ref=ref.rsplit('!',1)
        if name.startswith("'") and name.endswith("'"):name=name[1:-1].replace("''","'")
        if '[' in name:raise Unsupported('#REF!')
        sheet=b.sheet_named(name)
        if not sheet:raise CalcError('#REF!')
    if '[' in ref:
        tabname,expr=ref.split('[',1)
        info=b.table_refs.get(tabname.casefold())
        addr=calc.stack[-1][1] if calc.stack else 'A1'
        c,r,_,_=range_boundaries(addr)
        if not tabname:
            info=next((v for v in b.table_refs.values() if v[0]==sheet and v[1][0]<=c<=v[1][2] and v[1][1]<=r<=v[1][3]),None)
        if not info or not expr.endswith(']'):raise Unsupported('#NAME?')
        name,(lo,top,hi,end),headers,head,tail=info
        keys=[k.strip() for k in re.findall(r'\[([^\[\]]+)\]','['+expr)]
        if not keys:raise Unsupported('#NAME?')
        flags={k.casefold() for k in keys if k.startswith('#')}
        if flags-{'#all','#this row','#headers','#totals','#data'} or len(flags)>1:raise Unsupported('#NAME?')
        cols=[k.lstrip('@').casefold() for k in keys if not k.startswith('#')]
        if len(cols)>2 or len(cols)==2 and ']:' not in expr:raise Unsupported('#NAME?')
        if cols:
            names=[k.casefold() for k in headers]
            try:lo,hi=lo+names.index(cols[0]),lo+names.index(cols[-1])
            except ValueError:raise CalcError('#REF!')
        if expr.startswith('@') or '#this row' in flags:
            if not top+head<=r<=end-tail:raise CalcError('#VALUE!')
            top=end=r
        elif '#headers' in flags:end=top+head-1
        elif '#totals' in flags:top=end-tail+1
        elif '#all' not in flags:top+=head;end-=tail
        if end<top or hi<lo:raise CalcError('#REF!')
        return name,lo,top,hi,end
    if not re.fullmatch(r'(?:\$?[A-Za-z]{1,3}\$?[1-9]\d*(?::\$?[A-Za-z]{1,3}\$?[1-9]\d*)?|\$?[A-Za-z]{1,3}:\$?[A-Za-z]{1,3}|\$?\d+:\$?\d+)',ref):
        key=ref.casefold()
        scope=str(list(b.sheets).index(sheet))
        name=b.defined_ranges.get((scope,key),b.defined_ranges.get((None,key)))
        if not name or ',' in name or '(' in name or name.startswith('['):raise Unsupported('#NAME?')
        return bounds(calc,sheet,name.lstrip('='),depth+1)
    lo,top,hi,end=range_boundaries(ref.upper())
    if lo is None:lo,hi=1,16384
    if top is None:top,end=1,1048576
    if not (1<=lo<=hi<=16384 and 1<=top<=end<=1048576):raise CalcError('#REF!')
    return sheet,lo,top,hi,end

def addresses(calc,box,sparse=False):
    name,l,t,r,b=box;tab=calc.book.sheets[name]
    if sparse and (r-l+1)*(b-t+1)>10000:
        from .book import valid_addr
        active=tab.base.keys()|tab.changes.keys()|{a for n,a in calc.spilled if n==name}
        for addr in sorted(active,key=valid_addr):
            i,j=valid_addr(addr)
            if t<=i<=b and l<=j<=r:yield addr,i
        return
    if (r-l+1)*(b-t+1)>350000:raise Unsupported('#LIMIT!')
    for i in range(t,b+1):
        for j in range(l,r+1):yield get_column_letter(j)+str(i),i

def values(calc,box,force=False):
    name,l,t,r,b=box
    if not force and l==r and t==b:return calc.value(name,get_column_letter(l)+str(t))
    return Area(tuple(calc.value(name,a) for a,_ in addresses(calc,box)),r-l+1)

def resolve(calc,sheet,ref):
    key=ref.casefold().removeprefix('_xlpm.')
    if key in calc.variables:return calc.variables[key]
    return values(calc,bounds(calc,sheet,ref),':' in ref or ('[' in ref and '@' not in ref and '#This Row' not in ref))

def addr_arg(c,s,arg):
    if arg[:2]!=('value','RANGE'):raise Unsupported('#VALUE!')
    return bounds(c,s,arg[2])

def aggregate(c,s,op,args):
    special=op in ('SUBTOTAL','AGGREGATE')
    hidden=exclude=skip_errors=False
    if special:
        if len(args)<(3 if op=='AGGREGATE' else 2):raise CalcError('#VALUE!')
        code=int(numeric(c.evaluate(s,args[0])))
        if op=='AGGREGATE':
            opt=int(numeric(c.evaluate(s,args[1])))
            if not 0<=opt<=7:raise CalcError('#VALUE!')
            hidden=opt%2==1;exclude=opt<4;skip_errors=opt in (2,3,6,7)
            args=args[2:]
        else:
            hidden=code>=100;code-=100 if hidden else 0;exclude=True;args=args[1:]
        names=['AVERAGE','COUNT','COUNTA','MAX','MIN','PRODUCT','STDEV','STDEVP','SUM','VAR','VARP','MEDIAN']
        if not 1<=code<=len(names) or (op=='SUBTOTAL' and code>11):raise Unsupported('#VALUE!')
        op=names[code-1]
    result=[]
    for arg in args:
        if arg[:2]!=('value','RANGE') or arg[2].casefold().removeprefix('_xlpm.') in c.variables:
            v=c.evaluate(s,arg);result.extend(v.cells if isinstance(v,Area) else [v]);continue
        box=addr_arg(c,s,arg);name=box[0];tab=c.book.sheets[name]
        ignored=set(tab.hidden_rows) if hidden else set()
        if special and tab.filter_range:
            _,top,_,end=tab.filter_range
            ignored.update(i for i in tab.hidden_rows if top<i<=end)
        for a,i in addresses(c,box,True):
            if i in ignored:continue
            kind,raw=c.book.raw(name,a)
            if exclude and kind=='formula' and re.search(r'\b(?:SUBTOTAL|AGGREGATE)\s*\(',raw,re.I):continue
            try:result.append(c.value(name,a))
            except Unsupported:raise
            except CalcError:
                if skip_errors or op=='COUNT':continue
                if op=='COUNTA':result.append('error')
                else:raise
        if len(result)>1000000:raise Unsupported('#LIMIT!')
    nums=[numeric(n) for n in result if isinstance(n,(float,int,Decimal)) and not isinstance(n,bool)]
    if op=='COUNT':return len(nums)
    if op=='COUNTA':return sum(x is not None for x in result)
    if op=='SUM':return sum(nums,Decimal(0))
    if op=='PRODUCT':return math.prod(nums) if nums else 0
    if op=='MAX':return max(nums,default=0)
    if op=='MIN':return min(nums,default=0)
    if op=='AVERAGE':
        if not nums:raise CalcError('#DIV/0!')
        return sum(nums)/len(nums)
    try:return {'MEDIAN':statistics.median,'STDEV':statistics.stdev,'STDEVP':statistics.pstdev,'VAR':statistics.variance,'VARP':statistics.pvariance}[op](nums)
    except statistics.StatisticsError:raise CalcError('#DIV/0!')

def formatted(value,fmt,epoch):
    if isinstance(value,str):return value
    n=numeric(value);fmt=str(fmt).strip()
    if re.fullmatch(r'(?:yyyy|rrrr|yy|rr|mm|dd|hh|ss|[\s./:-])+',fmt,re.I) and re.search('[a-z]',fmt,re.I):
        d=from_excel(float(n),epoch);f=fmt.lower().replace('rrrr','yyyy').replace('rr','yy')
        f=f.replace('yyyy','%Y').replace('yy','%y').replace('dd','%d').replace('hh','%H').replace('ss','%S')
        f=f.replace('%H:mm','%H:%M').replace('mm','%m')
        return d.strftime(f)
    suffix=''
    end=re.search(r'(\s*)"([^"]*)"$',fmt)
    if end:suffix=end[1]+end[2];fmt=fmt[:end.start()]
    m=re.fullmatch(r'(#[ ,]##)?(0+)(?:[.,](0{1,15}))?(%)?',fmt)
    if not m or len(m[2])>200:raise Unsupported('#VALUE!')
    count=len(m[3] or '')
    if m[4]:n*=100
    n=n.quantize(Decimal(1).scaleb(-count),rounding=ROUND_HALF_UP)
    out=format(n,(',' if m[1] else '')+'.'+str(count)+'f').replace(',',' ').replace('.',',')
    return out.zfill(len(m[2])+(1+count if count else 0)+int(n<0))+(m[4] or '')+suffix

OPS=set('SUBTOTAL AGGREGATE VALUE TEXT ROW ROWS COLUMN COLUMNS OFFSET INDIRECT LET CHOOSE IFNA IFS ISERROR ISNA SWITCH RANDBETWEEN'.split())
def evaluate(c,s,op,args):
    def get(i):return c.evaluate(s,args[i])
    def num(i):return int(numeric(get(i)))
    n=len(args)
    if op in ('SUBTOTAL','AGGREGATE'):return aggregate(c,s,op,args)
    if op=='LET' and n>=3 and n%2==1:
        old=c.variables;c.variables=old.copy()
        try:
            for i in range(0,n-1,2):
                if args[i][:2]!=('value','RANGE'):raise CalcError('#NAME?')
                name=args[i][2].casefold().removeprefix('_xlpm.')
                if not re.fullmatch(r'[^\W\d][\w.]*',name) or re.fullmatch(r'[a-z]{1,3}\d+',name):raise CalcError('#NAME?')
                c.variables[name]=get(i+1)
            return get(n-1)
        finally:c.variables=old
    if op=='CHOOSE' and n>1:
        j=num(0)
        if j<1 or j>=n:raise CalcError('#VALUE!')
        return get(j)
    if op=='IFS' and n%2==0:
        for i in range(0,n,2):
            if get(i):return get(i+1)
        raise CalcError('#N/A')
    if op=='SWITCH' and n>=3:
        key=get(0)
        for i in range(1,n-1,2):
            if get(i)==key:return get(i+1)
        if n%2==0:return get(n-1)
        raise CalcError('#N/A')
    if op in ('IFNA','ISERROR','ISNA') and n==(2 if op=='IFNA' else 1):
        try:v=get(0)
        except Unsupported:raise
        except CalcError as err:
            if op=='IFNA':
                if str(err)=='#N/A':return get(1)
                raise
            return op=='ISERROR' or str(err)=='#N/A'
        return v if op=='IFNA' else False
    if op in ('ROW','COLUMN','ROWS','COLUMNS') and n<=1:
        if not n and op in ('ROWS','COLUMNS'):raise CalcError('#VALUE!')
        name,l,t,r,b=addr_arg(c,s,args[0]) if n else bounds(c,s,c.stack[-1][1])
        return {'COLUMN':l,'ROW':t,'ROWS':b-t+1,'COLUMNS':r-l+1}[op]
    if op=='INDIRECT' and n in (1,2):
        if n==2 and not get(1):raise Unsupported('#REF!')
        return resolve(c,s,str(get(0)))
    if op=='OFFSET' and 3<=n<=5:
        name,l,t,r,b=addr_arg(c,s,args[0]);w=num(4) if n>4 else r-l+1;h=num(3) if n>3 else b-t+1
        l+=num(2);t+=num(1)
        if min(w,h)<1 or not (1<=l<=l+w-1<=16384 and 1<=t<=t+h-1<=1048576):raise CalcError('#REF!')
        return values(c,(name,l,t,l+w-1,t+h-1))
    if op=='VALUE' and n==1:
        from .book import user_value
        v=get(0)
        if not isinstance(v,str):return numeric(v)
        k,x=user_value(v.strip())
        if k=='number':return numeric(x)
        return numeric(v.strip().replace(',','.'))
    if op=='TEXT' and n==2:return formatted(get(0),get(1),c.book.epoch)
    if op=='RANDBETWEEN' and n==2:
        lo,hi=math.ceil(numeric(get(0))),math.floor(numeric(get(1)))
        if lo>hi:raise CalcError('#NUM!')
        return random.randint(lo,hi)
    raise CalcError('#VALUE!')

