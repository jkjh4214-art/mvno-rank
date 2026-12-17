#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""엔진 테스트 러너 (Node 없는 환경용, quickjs)
사용: python3 tools/run-tests-quickjs.py
"""
import json
import os
import sys

import quickjs

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)

ctx = quickjs.Context()
ctx.eval("var __out = [];")
ctx.eval("var console = { log: function(){ __out.push(Array.prototype.slice.call(arguments).join(' ')); }, error: function(){ __out.push('ERR ' + Array.prototype.slice.call(arguments).join(' ')); } };")
ctx.eval("var __exitCode = 0; var process = { exit: function (code) { __exitCode = code || 0; } };")

with open(os.path.join(ROOT, "engine.js"), encoding="utf-8") as f:
    ctx.eval(f.read())
ctx.eval("var MvnoEngine = (typeof MvnoEngine !== 'undefined') ? MvnoEngine : (this.MvnoEngine || globalThis.MvnoEngine);")

with open(os.path.join(ROOT, "plans.json"), encoding="utf-8") as f:
    data = json.load(f)
ctx.eval("var MVNO_DATA = " + json.dumps(data, ensure_ascii=False) + ";")

with open(os.path.join(ROOT, "tests", "engine.test.js"), encoding="utf-8") as f:
    test_src = f.read()

try:
    ctx.eval(test_src)
except Exception as exc:
    print(ctx.eval("__out.join('\\n')"))
    print("JS 오류:", exc)
    sys.exit(1)

print(ctx.eval("__out.join('\\n')"))
code = ctx.eval("__exitCode")
print("exit", code)
sys.exit(int(code))
