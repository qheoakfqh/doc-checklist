"""docs/plan.html(IFC 뷰어+작업계획서)을 현장 툴킷(docs/toolkit/index.html) 안의 내장 IFC 앱으로 넣음"""
import re, base64, gzip, os
root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
tk_p = os.path.join(root, "docs", "toolkit", "index.html")
s = open(tk_p, encoding="utf-8").read()
plan = open(os.path.join(root, "docs", "plan.html"), encoding="utf-8").read()
b64 = base64.b64encode(gzip.compress(plan.encode("utf-8"), 9)).decode()
m = re.search(r'(<script type="application/octet-stream" id="emb-ifc">)(.*?)(</script>)', s, re.S)
s = s[:m.start(2)] + b64 + s[m.end(2):]
open(tk_p, "w", encoding="utf-8").write(s)
print("툴킷 IFC 앱 갱신:", len(plan), "→", len(b64))
