"""第 06 章的实验。分两部分：

一、用开源的 Embedding 模型 bge-small-zh-v1.5 给每一块和每个问题算向量，存进 vec06.json。
    需要 numpy、onnxruntime，以及模型文件（见下面的 MODEL_DIR）。没有模型时跳过这一步，直接用 vec06.json。
二、让大模型当重排器。有密钥就调用并录进 rec06.json，没密钥回放。

    LLM_API_KEY   你的密钥。只放在环境变量里，不要写进代码。
    LLM_BASE_URL  默认 https://api.deepseek.com
    LLM_MODEL     默认 deepseek-flash
    EMBED_MODEL   模型文件夹，默认是仓库根目录下的 .models/bge-small-zh-v1.5，
                  里面要有 model.onnx 和 vocab.txt（从 Hugging Face 的 Xenova/bge-small-zh-v1.5 下载）
"""
import json
import os
import sys
import time
import unicodedata
import urllib.error
import urllib.request
from pathlib import Path

from ch06 import CHUNKS, QUESTIONS, bm25, hybrid, position, vector

HERE = Path(__file__).parent
MODEL_DIR = Path(os.environ.get("EMBED_MODEL", HERE.parent / ".models" / "bge-small-zh-v1.5"))
VECTORS = HERE / "vec06.json"


def wordpiece(text, vocab):
    """BERT 的切词：汉字一个字一个 token，英文和数字先整体查词表，查不到再拆成小片。"""
    text = unicodedata.normalize("NFKC", text).lower()
    pieces, word = [], ""
    for char in text + " ":
        if char.isalnum() and not "\u4e00" <= char <= "\u9fff":
            word += char
            continue
        if word:
            start = 0
            while start < len(word):
                end = len(word)
                while end > start and ("##" * (start > 0) + word[start:end]) not in vocab:
                    end -= 1
                if end == start:
                    pieces.append("[UNK]")
                    break
                pieces.append("##" * (start > 0) + word[start:end])
                start = end
            word = ""
        if not char.isspace():
            pieces.append(char if char in vocab else "[UNK]")
    return ["[CLS]"] + pieces[:510] + ["[SEP]"]


def embed(texts, session, vocab, np):
    """一段文字进去，一个向量出来。取 [CLS] 位置的输出，再归一化成长度 1。"""
    out = []
    for text in texts:
        ids = np.array([[vocab[piece] for piece in wordpiece(text, vocab)]], dtype=np.int64)
        feeds = {"input_ids": ids, "attention_mask": np.ones_like(ids), "token_type_ids": np.zeros_like(ids)}
        hidden = session.run(None, feeds)[0][0, 0]
        out.append([round(float(x), 5) for x in hidden / np.linalg.norm(hidden)])
    return out


if (MODEL_DIR / "model.onnx").exists():
    import numpy as np
    import onnxruntime

    vocab = {line.rstrip("\n"): i for i, line in enumerate((MODEL_DIR / "vocab.txt").open(encoding="utf8"))}
    session = onnxruntime.InferenceSession(str(MODEL_DIR / "model.onnx"), providers=["CPUExecutionProvider"])
    start = time.time()
    chunk_vectors = embed([path + "\n" + text for _, path, text in CHUNKS], session, vocab, np)
    chunk_time = time.time() - start
    # bge 的用法：问题前面要加一句固定的话，文档不加
    prefix = "为这个句子生成表示以用于检索相关文章："
    start = time.time()
    question_vectors = embed([prefix + question for _, question, _ in QUESTIONS], session, vocab, np)
    question_time = time.time() - start
    VECTORS.write_text(json.dumps({
        "model": "BAAI/bge-small-zh-v1.5", "dimension": len(chunk_vectors[0]),
        "seconds": {"chunks": round(chunk_time, 2), "questions": round(question_time, 2)},
        "chunks": {name: v for (name, _, _), v in zip(CHUNKS, chunk_vectors)},
        "questions": {question: v for (_, question, _), v in zip(QUESTIONS, question_vectors)},
    }, ensure_ascii=False) + "\n", encoding="utf8")
    print(f"已用本机的模型算出 {len(chunk_vectors) + len(question_vectors)} 个向量，存进 {VECTORS.name}")
vectors = json.loads(VECTORS.read_text(encoding="utf8"))
print(f"向量模型 {vectors['model']}，每个向量 {vectors['dimension']} 维")
print(f"在一台普通笔记本的 CPU 上，{len(CHUNKS)} 块算了 {vectors['seconds']['chunks']} 秒，{len(QUESTIONS)} 个问题算了 {vectors['seconds']['questions']} 秒\n")

KEY = os.environ.get("LLM_API_KEY") or os.environ.get("DEEPSEEK_API_KEY")
BASE = os.environ.get("LLM_BASE_URL", "https://api.deepseek.com").rstrip("/")
MODEL = os.environ.get("LLM_MODEL", "deepseek-flash")
RECORD = HERE / "rec06.json"
if KEY:
    tape = {"model": MODEL, "base_url": BASE, "calls": []}
else:
    if not RECORD.exists():
        sys.exit("没有找到 rec06.json。请先设置 LLM_API_KEY 再运行，录一份响应。")
    tape = json.loads(RECORD.read_text(encoding="utf8"))
    print(f"没有密钥，回放 {tape['model']} 的录制响应\n")
calls = iter(tape["calls"])
TEXT = {name: f"[{path}]\n{text}" for name, path, text in CHUNKS}
RULE = """你是检索系统里的重排器。给你一个问题和几段编了号的资料，请按“对回答这个问题有多大用”从高到低排序。
只输出一个 JSON 对象：{"order": [资料的编号，按从最有用到最没用排列]}，每个编号出现一次。"""


def rerank(question, candidates):
    """让大模型给候选重新排序。返回（新的顺序，这次调用花了几秒）。"""
    if not KEY:
        saved = next(calls)
        return [candidates[i - 1] for i in saved["order"]], saved["seconds"]
    listing = "\n\n".join(f"资料 {i}：{TEXT[name]}" for i, name in enumerate(candidates, 1))
    body = {"model": MODEL, "temperature": 0, "max_tokens": 200, "response_format": {"type": "json_object"},
            "messages": [{"role": "system", "content": RULE},
                         {"role": "user", "content": f"问题：{question}\n\n{listing}"}]}
    if "deepseek" in BASE:
        body["thinking"] = {"type": "disabled"}
    request = urllib.request.Request(BASE + "/chat/completions", data=json.dumps(body).encode("utf8"),
                                     headers={"Content-Type": "application/json", "Authorization": "Bearer " + KEY})
    start = time.time()
    try:
        with urllib.request.urlopen(request, timeout=120) as response:
            reply = json.load(response)
    except urllib.error.HTTPError as error:
        sys.exit(f"接口返回 {error.code}：{error.read().decode('utf8', 'replace')[:300]}")
    seconds = round(time.time() - start, 2)
    order = [i for i in json.loads(reply["choices"][0]["message"]["content"])["order"] if 1 <= i <= len(candidates)]
    order = list(dict.fromkeys(order)) + [i for i in range(1, len(candidates) + 1) if i not in order]
    tape["calls"].append({"order": order, "seconds": seconds, "usage": reply["usage"]})
    return [candidates[i - 1] for i in order], seconds


# 实验一：混合检索的前 10 名，交给大模型重排
print("实验一　混合检索取前 10 名，再让大模型重排。数字是第一个正确的块排在第几")
print("重排前　重排后　耗时　　问题")
before_top1 = after_top1 = 0
spent = []
for kind, question, gold in QUESTIONS:
    candidates = hybrid(question, vectors)[:10]
    ranked, seconds = rerank(question, candidates)
    before, after = position(candidates, gold), position(ranked, gold)
    before_top1 += before == 1
    after_top1 += after == 1
    spent.append(seconds)
    print(f"{before or '-':>4}　　{after or '-':>4}　　{seconds:>4} 秒　{question}")
print(f"正确的块排在第 1 名的题：重排前 {before_top1} 道，重排后 {after_top1} 道，一共 {len(QUESTIONS)} 道")
print(f"重排每次调用平均 {sum(spent) / len(spent):.2f} 秒，最慢 {max(spent)} 秒")

# 实验二：候选里根本没有正确的块，重排也没用
question, gold = "电脑开不了机找谁", {"c23"}
candidates = bm25(question)[:10]
ranked, seconds = rerank(question, candidates)
print(f"\n实验二　{question}（只用关键词检索的前 10 名做候选）")
print(f"候选里有没有正确的块：{'有' if position(candidates, gold) else '没有'}")
print(f"重排后排在第一的是：{TEXT[ranked[0]].splitlines()[0]}")
print(f"重排后正确的块排在第几：{position(ranked, gold) or '找不到'}")

if KEY:
    RECORD.write_text(json.dumps(tape, ensure_ascii=False, indent=1) + "\n", encoding="utf8")
    print(f"\n已把 {len(tape['calls'])} 次响应存进 {RECORD.name}")
