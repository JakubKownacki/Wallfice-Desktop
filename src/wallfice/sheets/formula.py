"""Small deterministic calculator for the editable XLSX subset; never executes workbook code."""

from dataclasses import dataclass
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP, ROUND_DOWN, ROUND_UP
from functools import lru_cache
import math
import operator
import re



class CalcError(ValueError):
    pass


class Unsupported(CalcError):
    pass


@dataclass(frozen=True)
class Area:
    cells: tuple
    cols: int = 1


class Parser:
    precedence = {"=":1, "<>":1, "<":1, ">":1, "<=":1, ">=":1, "&":2,
                  "+":3, "-":3, "*":4, "/":4, "^":5}

    def __init__(self, formula):
        from openpyxl.formula.tokenizer import Tokenizer
        if len(formula) > 8192:
            raise CalcError("#VALUE!")
        self.parts = [t for t in Tokenizer(formula).items if t.type not in ('WSPACE', 'WHITE-SPACE')]
        self.pos = 0

    def current(self):
        return self.parts[self.pos] if self.pos < len(self.parts) else None

    def pop(self):
        t = self.current()
        if t is None:
            raise CalcError("#VALUE!")
        self.pos += 1
        return t

    def term(self, minimum=0):
        t = self.pop()
        if t.type == 'OPERAND':
            node = ('value', t.subtype, t.value)
        elif t.type=="OPERATOR-PREFIX":
            node = ('unary', t.value, self.term(6))
        elif t.type=="PAREN" and t.subtype=="OPEN":
            node = self.term()
            if self.pop().value != ')':
                raise CalcError("#VALUE!")
        elif t.type=="FUNC" and t.subtype=="OPEN":
            args = []
            if self.current() and self.current().value != ')':
                args.append(self.term())
                while self.current() and self.current().type == 'SEP':
                    self.pop()
                    args.append(self.term())
            if self.pop().value != ')':
                raise CalcError("#VALUE!")
            node = ('call', t.value[:-1].upper(), tuple(args))
        else:
            raise Unsupported("#NAME?")
        while (t := self.current()) is not None:
            if t.type == 'OPERATOR-POSTFIX' and t.value == '%':
                self.pop()
                node = ('unary', '%', node)
                continue
            if t.type != 'OPERATOR-INFIX' or self.precedence.get(t.value, 0) < max(1, minimum):
                break
            self.pop()
            node = ('binary', t.value, node, self.term(self.precedence[t.value] + 1))
        return node


@lru_cache(maxsize=4096)
def tree(formula):
    parser = Parser(formula)
    result = parser.term()
    if parser.current():
        raise Unsupported("#NAME?")
    return result


def numeric(value):
    if value is None or value == '':
        return Decimal(0)
    if isinstance(value, bool):
        return Decimal(int(value))
    try:
        n = Decimal(str(value))
        if not n.is_finite():
            raise InvalidOperation()
        return n
    except (ValueError,InvalidOperation):
        raise CalcError("#VALUE!")


def cells_for(sheet, ref):
    from openpyxl.utils.cell import get_column_letter, range_boundaries
    if '!' in ref:
        sheet, ref = ref.rsplit('!', 1)
        if sheet.startswith("'") and sheet.endswith("'"):
            sheet = sheet[1:-1].replace("''", "'")
    if not re.fullmatch('\\$?[A-Za-z]{1,3}\\$?[1-9]\\d*(?::\\$?[A-Za-z]{1,3}\\$?[1-9]\\d*)?', ref):
        raise Unsupported("#NAME?")
    c, r, c2, r2 = range_boundaries(ref.replace('$', '').upper())
    if not (1 <= c <= c2 <= 16384 and 1 <= r <= r2 <= 1048576):
        raise CalcError("#REF!")
    if (r2 - r + 1) * (c2 - c + 1) > 200000:
        raise Unsupported("#LIMIT!")
    return (sheet, tuple((f'{get_column_letter(j)}{i}' for i in range(r, r2 + 1) for j in range(c, c2 + 1))))


def meets_criterion(value, criterion):
    if not isinstance(criterion,str):
        if isinstance(criterion,bool):
            return isinstance(value,bool) and value==criterion
        if isinstance(value,bool):
            return False
        return value==criterion
    prefix = re.match(r'^(<=|>=|<>|=|<|>)',criterion)
    op = prefix[1] if prefix else '='
    text = criterion[len(prefix[1]):] if prefix else criterion
    compare = {'=':operator.eq,'<>':operator.ne,'<':operator.lt,'>':operator.gt,'<=':operator.le,'>=':operator.ge}[op]
    if re.fullmatch(r'[-+]?(?:\d+(?:[.,]\d*)?|[.,]\d+)',text):
        text = text.replace(",",".")
        if isinstance(value,(Decimal,int,float)) and not isinstance(value,bool):
            return compare(numeric(value),Decimal(text))
        return op=='<>'
    actual = '' if value is None else str(value)
    if op in ('=','<>') and any(c in text for c in '*?~'):
        if not isinstance(value,str):
            return op=='<>'
        # Iterative glob matching. A single star fallback avoids recursive regex backtracking.
        tokens = []
        i = 0
        pattern = text.casefold()
        while i<len(pattern):
            t = pattern[i]
            if t=='~' and i+1<len(pattern) and pattern[i+1] in '*?~':
                i += 1
                tokens.append(('literal',pattern[i]))
            else:
                tokens.append((t if t in '*?' else 'literal',t))
            i += 1
        word = actual.casefold()
        i = j = 0
        star = -1
        retry = 0
        while i<len(word):
            if j<len(tokens) and (tokens[j][0]=='?' or tokens[j]==('literal',word[i])):
                i += 1
                j += 1
            elif j<len(tokens) and tokens[j][0]=='*':
                star,retry = j,i
                j += 1
            elif star>=0:
                retry += 1
                i,j = retry,star+1
            else:
                return op=='<>'
        result = all(t[0]=='*' for t in tokens[j:])
        return result if op=='=' else not result
    return compare(actual.casefold(),text.casefold())


class Calculator:
    def __init__(self, book):
        self.book = book
        self.reset()

    def reset(self):
        self.stack=[];self.variables={}
        self.prepared=False
        self.spilled={}
        self.cache = {}
        self.evaluating = set()

    def value(self, sheet, addr):
        from openpyxl.formula.tokenizer import TokenizerError
        if not self.prepared:
            from .arrays import prepare
            prepare(self)
        key = (sheet, addr)
        if key in self.spilled:return self.spilled[key]
        if key in self.cache:
            stored = self.cache[key]
            if isinstance(stored, CalcError):
                raise stored
            return stored
        raw = self.book.raw(sheet, addr)
        if raw[0] == 'error':
            raise CalcError(raw[1])
        if raw[0] != 'formula':
            return raw[1]
        if key in self.evaluating or len(self.evaluating) > 150:
            raise CalcError("#CYCLE!")
        self.evaluating.add(key)
        self.stack.append(key);previous=self.variables;self.variables={}
        try:
            node=tree(raw[1])
            v = self.evaluate(sheet,node)
            if isinstance(v, Area):
                from .arrays import START,spill
                if not START.match(raw[1]) or not self.book.editable(sheet,addr):
                    raise Unsupported("#VALUE!")
                v=spill(self,sheet,addr,v)
            if isinstance(v, Decimal) and (not v.is_finite() or not math.isfinite(float(v))):
                raise CalcError("#NUM!")
            self.cache[key] = v
            return v
        except CalcError as exc:
            self.cache[key] = exc
            raise
        except (ArithmeticError,ValueError,TypeError,IndexError,RecursionError,TokenizerError) as exc:
            error=CalcError("#VALUE!")
            self.cache[key] = error
            raise error from exc
        finally:
            self.evaluating.discard(key)
            self.stack.pop();self.variables=previous

    def evaluate(self, sheet, node):
        from openpyxl.utils.cell import range_boundaries
        kind, op, *rest = node
        if kind == 'value':
            v = rest[0]
            if op == 'RANGE':
                from .references import resolve
                return resolve(self,sheet,v)
            if op == 'NUMBER':
                return numeric(v)
            if op == 'TEXT':
                return v[1:-1].replace('""', '"')
            if op == 'LOGICAL':
                return v == 'TRUE'
            raise CalcError(v if op=="ERROR" else "#VALUE!")
        if kind == 'unary':
            a = numeric(self.evaluate(sheet, rest[0]))
            return -a if op == '-' else a / 100 if op == '%' else a
        if kind == 'binary':
            a, b = (self.evaluate(sheet, x) for x in rest)
            if op == '&':
                return ''.join((str(x) if x is not None else '' for x in (a, b)))
            compare = {'=': operator.eq, '<>': operator.ne, '<': operator.lt, '>': operator.gt, '<=': operator.le, '>=': operator.ge}
            if op in compare:
                if isinstance(a,Area) and not isinstance(b,Area):
                    def test(x):
                        if isinstance(x,str) or isinstance(b,str):
                            return compare[op](str(x if x is not None else "").casefold(),str(b if b is not None else "").casefold())
                        return compare[op](numeric(x),numeric(b))
                    return Area(tuple(test(x) for x in a.cells),a.cols)
                if isinstance(a, str) or isinstance(b, str):
                    a, b = (str(x if x is not None else '').casefold() for x in (a, b))
                else:
                    a, b = (numeric(a), numeric(b))
                return compare[op](a, b)
            a, b = (numeric(a), numeric(b))
            if op == '/' and (not b):
                raise CalcError("#DIV/0!")
            if op == '^' and abs(b) > 1000:
                raise CalcError("#NUM!")
            return {'+': operator.add, '-': operator.sub, '*': operator.mul, '/': operator.truediv, '^': operator.pow}[op](a, b)
        args = rest[0]
        op=op.removeprefix("_XLFN.").removeprefix("_XLWS.")
        from . import references
        if op in references.OPS:return references.evaluate(self,sheet,op,args)
        if op in ('SUM','MIN','MAX','AVERAGE','PRODUCT','COUNT','COUNTA') and any(a[:2]==('value','RANGE') and ':' in a[2] for a in args):
            return references.aggregate(self,sheet,op,args)
        from .arrays import FUNCTIONS,calculate
        if op in FUNCTIONS:return calculate(self,sheet,op,args)
        if op in ("MATCH","XLOOKUP") and len(args) in ((2,3) if op=="MATCH" else (3,4,5,6)):
            needle=self.evaluate(sheet,args[0])
            col=self.evaluate(sheet,args[1])
            if not isinstance(col,Area) or col.cols not in (1,len(col.cells)):raise CalcError("#VALUE!")
            if op=="MATCH":
                if len(args)<3 or numeric(self.evaluate(sheet,args[2]))!=0:raise Unsupported("#N/A")
            else:
                if len(args)>=5 and numeric(self.evaluate(sheet,args[4]))!=0:raise Unsupported("#N/A")
                if len(args)==6 and numeric(self.evaluate(sheet,args[5]))!=1:raise Unsupported("#N/A")
            def norm(x):return x.casefold() if isinstance(x,str) else x
            idx=next((i for i,v in enumerate(col.cells) if norm(v)==norm(needle)),None)
            if idx is None:
                if op=="XLOOKUP" and len(args)>3:return self.evaluate(sheet,args[3])
                raise CalcError("#N/A")
            if op=="MATCH":return idx+1
            out=self.evaluate(sheet,args[2])
            if not isinstance(out,Area) or len(out.cells)!=len(col.cells) or out.cols!=col.cols:raise CalcError("#VALUE!")
            return 0 if out.cells[idx] is None else out.cells[idx]
        if op == 'IF' and len(args) in (2, 3):
            if self.evaluate(sheet, args[0]):
                return self.evaluate(sheet, args[1])
            return self.evaluate(sheet, args[2]) if len(args) == 3 else False
        if op=='IFERROR' and len(args)==2:
            try:
                return self.evaluate(sheet,args[0])
            except Unsupported:
                raise
            except CalcError:
                return self.evaluate(sheet,args[1])
        if op=='VLOOKUP' and len(args) in (3,4):
            needle=self.evaluate(sheet,args[0])
            node=args[1]
            if node[:2]!=('value','RANGE'):
                raise Unsupported('#VALUE!')
            table,refs=cells_for(sheet,node[2])
            table=self.book.sheet_named(table)
            if table is None:raise CalcError('#REF!')
            c,r,cc,rr=range_boundaries(node[2].rsplit('!',1)[-1].replace('$','').upper())
            width=cc-c+1
            column=int(numeric(self.evaluate(sheet,args[2])))
            if column<1:raise CalcError('#VALUE!')
            if column>width:raise CalcError('#REF!')
            approx=bool(self.evaluate(sheet,args[3])) if len(args)==4 else True
            isnum=lambda x:isinstance(x,(Decimal,float,int)) and not isinstance(x,bool)
            result=None
            for i in range(0,len(refs),width):
                key=self.value(table,refs[i])
                if isinstance(needle,str) and isinstance(key,str):
                    a,b=key.casefold(),needle.casefold()
                    match=(a==b) if approx else meets_criterion(key,'='+needle)
                elif (isnum(needle) and isnum(key)) or isinstance(needle,bool) and isinstance(key,bool):
                    a,b=key,needle
                    match=a==b
                else:
                    continue
                if match and not approx:
                    result=i
                    break
                if approx and a<=b:result=i
                elif approx and a>b:break
            if result is None:raise CalcError('#N/A')
            value=self.value(table,refs[result+column-1])
            return 0 if value is None else value
        from .functions import OPS,calc
        if op in OPS:return calc(op,[self.evaluate(sheet,x) for x in args],self.book.epoch)
        if op not in {'SUMPRODUCT','AND','OR','NOT','MID','MOD','CONCAT','CONCATENATE','INDEX','SUM', 'COUNT', 'ROUND', 'MIN', 'MAX', 'AVERAGE', 'SUMIFS',
                      'COUNTIFS','AVERAGEIF','MEDIAN','ROUNDUP','ROUNDDOWN','LEFT','RIGHT','TRIM','COUNTIF','SUMIF','ABS','COUNTA','PRODUCT','LEN','UPPER','LOWER'}:
            raise Unsupported("#NAME?")
        values = [self.evaluate(sheet, x) for x in args]
        def vector(x):
            return x.cells if isinstance(x, Area) else (x,)
        if op=="INDEX" and len(values) in (2,3) and isinstance(values[0],Area):
            a=values[0]
            row=int(numeric(values[1]))
            col=int(numeric(values[2])) if len(values)==3 else 1
            if len(values)==2 and len(a.cells)==a.cols:row,col=1,row
            if not (1<=row<=len(a.cells)//a.cols and 1<=col<=a.cols):raise CalcError("#REF!")
            v=a.cells[(row-1)*a.cols+col-1]
            return v if v is not None else 0
        if op=="SUMPRODUCT" and values:
            cols=[vector(v) for v in values]
            if len({(len(vector(v)),getattr(v,"cols",1)) for v in values})!=1:raise CalcError("#VALUE!")
            return sum(math.prod(numeric(x) if isinstance(x,(int,float,Decimal)) and not isinstance(x,bool) else 0 for x in row) for row in zip(*cols))
        if op in ("AND","OR","NOT"):
            if op=="NOT" and len(values)==1:return not numeric(values[0])
            logical=[bool(numeric(x)) for v in values for x in vector(v) if x is not None and not isinstance(x,str)]
            if not logical or op=="NOT":raise CalcError("#VALUE!")
            return all(logical) if op=="AND" else any(logical)
        if op=="MOD" and len(values)==2:
            a,b=map(numeric,values)
            if not b:raise CalcError("#DIV/0!")
            return a-b*math.floor(a/b)
        if op=="MID" and len(values)==3:
            start,n=int(numeric(values[1]))-1,int(numeric(values[2]))
            if start<0 or n<0:raise CalcError("#VALUE!")
            return str(values[0] if values[0] is not None else "")[start:start+n]
        if op in ("CONCAT","CONCATENATE"):
            result="".join(str(x) for v in values for x in vector(v) if x is not None)
            if len(result)>32767:raise CalcError("#VALUE!")
            return result
        if op in ('COUNTIF','SUMIF','AVERAGEIF') and (len(values)==2 or (op!='COUNTIF' and len(values)==3)):
            criteria = vector(values[0])
            amounts = vector(values[-1]) if len(values)==3 else criteria
            if len(amounts)!=len(criteria):
                raise Unsupported("#VALUE!")
            matches = [i for i,v in enumerate(criteria) if meets_criterion(v,values[1])]
            if op=='COUNTIF':
                return len(matches)
            nums=[numeric(amounts[i]) for i in matches if isinstance(amounts[i],(int,float,Decimal)) and not isinstance(amounts[i],bool)]
            if op=='AVERAGEIF':
                if not nums:raise CalcError('#DIV/0!')
                return sum(nums)/len(nums)
            return sum(nums,Decimal(0))
        if op=='COUNTIFS' and len(values)>=2 and len(values)%2==0:
            pairs=[(vector(values[i]),values[i+1]) for i in range(0,len(values),2)]
            count=len(pairs[0][0])
            if any(len(col)!=count for col,_ in pairs):raise CalcError('#VALUE!')
            return sum(all(meets_criterion(col[i],c) for col,c in pairs) for i in range(count))
        if op in ('LEFT','RIGHT','TRIM') and len(values) in (1,2):
            txt='' if values[0] is None else str(values[0])
            if op=='TRIM' and len(values)==1:return ' '.join(s for s in txt.split(' ') if s)
            if op=='TRIM':raise CalcError('#VALUE!')
            length=int(numeric(values[1])) if len(values)==2 else 1
            if length<0:raise CalcError('#VALUE!')
            return txt[:length] if op=='LEFT' else txt[-length:] if length else ''
        if op=='ABS' and len(values)==1:
            return abs(numeric(values[0]))
        if op=='COUNTA':
            return sum(x is not None for v in values for x in vector(v))
        if op in ('LOWER','UPPER','LEN') and len(values)==1 and not isinstance(values[0],Area):
            text = '' if values[0] is None else str(values[0])
            return len(text) if op=='LEN' else text.upper() if op=='UPPER' else text.lower()
        if op == 'SUMIFS' and len(values) >= 3 and len(values) % 2:
            amounts = vector(values[0])
            criteria = [(vector(values[i]), values[i + 1]) for i in range(1, len(values), 2)]
            if any((len(col) != len(amounts) for col, _ in criteria)):
                raise CalcError("#VALUE!")
            return sum((numeric(x) for i,x in enumerate(amounts) if isinstance(x,(int,float,Decimal))
                        and not isinstance(x,bool) and all(meets_criterion(col[i],c) for col,c in criteria)),Decimal(0))
        if op in ('ROUND','ROUNDUP','ROUNDDOWN') and len(values) == 2:
            places = int(numeric(values[1]))
            if abs(places) > 30:
                raise CalcError("#NUM!")
            return numeric(values[0]).quantize(Decimal(1).scaleb(-places), rounding={"ROUND":ROUND_HALF_UP,"ROUNDDOWN":ROUND_DOWN,"ROUNDUP":ROUND_UP}[op])
        nums = [numeric(x) for v in values for x in vector(v) if isinstance(x, (int, float, Decimal)) and (not isinstance(x, bool))]
        if op=='MEDIAN' and nums:
            from statistics import median
            return median(nums)
        if op == 'PRODUCT':
            return math.prod(nums) if nums else Decimal(0)
        if op == 'SUM':
            return sum(nums, Decimal(0))
        if op == 'COUNT':
            return Decimal(len(nums))
        if op == 'MIN':
            return min(nums, default=Decimal(0))
        if op == 'MAX':
            return max(nums, default=Decimal(0))
        if op == 'AVERAGE' and nums:
            return sum(nums, Decimal(0)) / len(nums)
        raise CalcError("#DIV/0!" if op=="AVERAGE" else "#VALUE!")
