# Turns the INSERT rows of rule and seed SQL files into one JSON file: {table: [row]}.
#   python3 sql2json.py <out.json> <file.sql> ...
import re,json,sys
def rows(path):
    s=open(path).read(); out={}
    for m in re.finditer(r'INSERT INTO (\w+) \(([^)]*)\) VALUES \(',s):
        i=m.end(); vals=[]; 
        while True:
            while s[i] in ' \n': i+=1
            if s[i]=="'":
                j=i+1; b=''
                while True:
                    if s[j]=="'" and s[j+1]=="'": b+="'"; j+=2; continue
                    if s[j]=="'": break
                    b+=s[j]; j+=1
                i=j+1; v=b
                c=re.match(r'::\w+',s[i:]); 
                if c: i+=c.end(); v=json.loads(b) if c.group(0)=='::jsonb' else b
            else:
                j=re.compile(r'[,)]').search(s,i).start(); t=s[i:j].strip(); i=j
                v=None if t=='NULL' else True if t.lower()=='true' else False if t.lower()=='false' else (float(t) if re.fullmatch(r'-?[\d.]+',t) else t)
            vals.append(v)
            while s[i] in ' \n': i+=1
            if s[i]==')': break
            i+=1
        out.setdefault(m[1],[]).append(dict(zip([c.strip() for c in m[2].split(',')],vals)))
    return out
d={}
for p in sys.argv[2:]:
    for k,v in rows(p).items(): d.setdefault(k,[]).extend(v)
json.dump(d,open(sys.argv[1],'w'))
