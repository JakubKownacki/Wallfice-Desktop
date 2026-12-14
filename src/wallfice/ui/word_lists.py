from PySide6.QtGui import QTextListFormat
from wallfice.editors.word_paragraph import number


def apply_list_display(cursor,info,lists):
    num,level,kind,label,start=info
    fmt=QTextListFormat()
    if kind=="bullet":
        style={"○":QTextListFormat.Style.ListCircle,"▪":QTextListFormat.Style.ListSquare,"■":QTextListFormat.Style.ListSquare}.get(label,QTextListFormat.Style.ListDisc)
    else:
        style={"upperLetter":QTextListFormat.Style.ListUpperAlpha,"lowerLetter":QTextListFormat.Style.ListLowerAlpha,"upperRoman":QTextListFormat.Style.ListUpperRoman,
               "lowerRoman":QTextListFormat.Style.ListLowerRoman}.get(kind,QTextListFormat.Style.ListDecimal)
        value=number(start,kind)
        pos=label.rfind(value)
        if pos>=0:
            fmt.setNumberPrefix(label[:pos])
            fmt.setNumberSuffix(label[pos+len(value):])
    fmt.setStyle(style)
    fmt.setIndent(level+1)
    key=(num,level,fmt.numberPrefix(),fmt.numberSuffix(),cursor.currentTable())
    entry=lists.get(key)
    if entry and (kind=="bullet" or entry[1]+1==start):
        obj=entry[0]
        obj.add(cursor.block())
    else:
        fmt.setStart(max(1,start))
        obj=cursor.createList(fmt)
    lists[key]=(obj,start)
