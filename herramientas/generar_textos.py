"""Genera modelos/textos.npz: los vectores de las frases de textos.py según el
codificador de texto de CLIP. Solo hace falta al cambiar las frases, no en la compu
de uso (así el paquete no lleva el modelo de texto, 250 MB).

    python3 herramientas/generar_textos.py RUTA/text_model.onnx RUTA/tokenizer.json

Modelo: Xenova/clip-vit-base-patch32 (onnx/text_model.onnx y tokenizer.json)."""

import json
import os
import re
import sys

import numpy as np
import onnxruntime as ort

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import textos  # noqa: E402

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "modelos", "textos.npz")


def _bytes_to_unicode():
    bs = list(range(ord("!"), ord("~") + 1)) + list(range(ord("¡"), ord("¬") + 1)) + list(range(ord("®"), ord("ÿ") + 1))
    cs = bs[:]
    n = 0
    for b in range(256):
        if b not in bs:
            bs.append(b)
            cs.append(256 + n)
            n += 1
    return dict(zip(bs, map(chr, cs)))


class ClipTokenizer:
    """BPE de CLIP mínimo: alcanza para frases en inglés sin acentos."""

    def __init__(self, path):
        with open(path) as f:
            m = json.load(f)["model"]
        self.vocab = m["vocab"]
        merges = [tuple(x.split(" ")) if isinstance(x, str) else tuple(x) for x in m["merges"]]
        self.ranks = {p: i for i, p in enumerate(merges)}
        self.b2u = _bytes_to_unicode()
        self.sot, self.eot = self.vocab["<|startoftext|>"], self.vocab["<|endoftext|>"]
        self.pat = re.compile(r"'s|'t|'re|'ve|'m|'ll|'d|[a-z]+|[0-9]|[^\sa-z0-9]+")

    def bpe(self, token):
        word = list(token[:-1]) + [token[-1] + "</w>"]
        while len(word) > 1:
            pairs = [(word[i], word[i + 1]) for i in range(len(word) - 1)]
            best = min(pairs, key=lambda p: self.ranks.get(p, float("inf")))
            if best not in self.ranks:
                break
            out, i = [], 0
            while i < len(word):
                if i < len(word) - 1 and (word[i], word[i + 1]) == best:
                    out.append(word[i] + word[i + 1])
                    i += 2
                else:
                    out.append(word[i])
                    i += 1
            word = out
        return word

    def encode(self, text):
        ids = [self.sot]
        for tok in self.pat.findall(" ".join(text.lower().split())):
            ids += [self.vocab[p] for p in self.bpe("".join(self.b2u[b] for b in tok.encode("utf-8")))]
        return ids + [self.eot]


def main():
    model, tokfile = sys.argv[1], sys.argv[2]
    tok = ClipTokenizer(tokfile)
    assert tok.encode("a photo of a cat") == [49406, 320, 1125, 539, 320, 2368, 49407], "tokenizador distinto"
    sess = ort.InferenceSession(model, providers=["CPUExecutionProvider"])
    phrases = textos.AUTOS + textos.RESTO
    embs = []
    for p in phrases:  # de a una: sin relleno no hay que preocuparse por la máscara
        e = sess.run(None, {"input_ids": np.array([tok.encode(p)], dtype=np.int64)})[0][0]
        embs.append(e / np.linalg.norm(e))
    is_car = np.array([True] * len(textos.AUTOS) + [False] * len(textos.RESTO))
    np.savez(OUT, emb=np.array(embs, dtype=np.float32), is_car=is_car, phrases=np.array(phrases))
    print(f"{len(phrases)} frases ({len(textos.AUTOS)} de autos) -> {os.path.normpath(OUT)}")


if __name__ == "__main__":
    main()
