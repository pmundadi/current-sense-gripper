"""Tiny S-expression reader for KiCad library files."""
import re
TOK = re.compile(r'\(|\)|"(?:\\.|[^"\\])*"|[^\s()]+')

def parse(text):
    stack = [[]]
    for m in TOK.finditer(text):
        t = m.group(0)
        if t == '(':
            stack.append([])
        elif t == ')':
            x = stack.pop(); stack[-1].append(x)
        else:
            stack[-1].append(t)
    return stack[0][0]

def find_symbol_text(lib_text, name):
    """Return raw text of top-level (symbol "name" ...) in a .kicad_sym file."""
    key = '(symbol "%s"' % name
    i = lib_text.find(key)
    while i != -1:
        # top level symbols are indented by 2 spaces
        if lib_text[i+len(key)] in ' \t\n\r':
            break
        i = lib_text.find(key, i + 1)
    assert i != -1, name
    depth = 0; j = i; instr = False
    while True:
        c = lib_text[j]
        if instr:
            if c == '\\': j += 1
            elif c == '"': instr = False
        else:
            if c == '"': instr = True
            elif c == '(': depth += 1
            elif c == ')':
                depth -= 1
                if depth == 0: return lib_text[i:j+1]
        j += 1

def pins(sym_tree):
    """Yield (number, x, y, angle, type) for all pins in a parsed symbol (lib coords, Y up)."""
    out = []
    def walk(n):
        if isinstance(n, list) and n:
            if n[0] == 'pin':
                at = next(c for c in n if isinstance(c, list) and c[0] == 'at')
                num = next(c for c in n if isinstance(c, list) and c[0] == 'number')[1].strip('"')
                out.append((num, float(at[1]), float(at[2]), float(at[3]), n[1]))
            else:
                for c in n: walk(c)
    walk(sym_tree)
    return out
