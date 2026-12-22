"""Lecture / écriture des bases Cyanide (.cdb) de Pro Cycling Manager.

Format (voir https://github.com/agfor/pcmdbedit/blob/HEAD/CDB_FORMAT.md) :
fichier = 0xFFFFFFFF + taille décompressée + taille compressée + flux zlib.
Le flux décompressé est un arbre de « chunks » :
  AAAAAAAA size type flags has_desc [len desc pad] BBBBBBBB data pad CCCCCCCC
Les tableaux : DDDDDDDD count elements... EEEEEEEE

Le parseur garde tout ce qu'il ne comprend pas sous forme d'octets bruts et
reconstruit le fichier à l'identique (testé octet pour octet).
"""
import struct
import zlib

A, B, C, D, E = 0xAAAAAAAA, 0xBBBBBBBB, 0xCCCCCCCC, 0xDDDDDDDD, 0xEEEEEEEE

CONTAINERS = {0x00, 0x10, 0x20}   # data = suite de chunks enfants
ARRAYS = {0x01, 0x12}             # data = tableau de chunks

T_INT, T_FLOAT, T_STR, T_BOOL, T_BYTE, T_SHORT, T_FLIST, T_ILIST = 0, 1, 2, 3, 4, 5, 10, 11
TYPE_NAMES = {0: "int32", 1: "float", 2: "texte", 3: "booléen", 4: "int8",
              5: "uint16", 10: "liste float", 11: "liste int"}


def _pad(n):
    return (4 - (n & 3)) & 3


class Chunk:
    __slots__ = ("type", "flags", "desc", "children", "raw", "is_array")

    def __init__(self, type_, flags=0, desc=None):
        self.type = type_
        self.flags = flags
        self.desc = desc          # bytes (sans le zéro final) ou None
        self.children = None      # list[Chunk] pour conteneurs/tableaux
        self.raw = b""            # données brutes pour les feuilles
        self.is_array = False

    def child(self, type_):
        for c in self.children or ():
            if c.type == type_:
                return c
        return None

    @property
    def name(self):
        return self.desc.decode("utf-8", "replace") if self.desc is not None else None


def _parse(buf, pos):
    magic, size, type_, flags, has_desc = struct.unpack_from("<5I", buf, pos)
    if magic != A:
        raise ValueError(f"chunk attendu à {pos:#x}")
    end = pos + size
    p = pos + 20
    ch = Chunk(type_, flags)
    if has_desc:
        (ln,) = struct.unpack_from("<I", buf, p)
        p += 4
        ch.desc = buf[p:p + ln - 1]
        p += ln
        p += _pad(p)
    if struct.unpack_from("<I", buf, p)[0] != B:
        raise ValueError(f"séparateur attendu à {p:#x}")
    p += 4
    data_end = end - 4
    if struct.unpack_from("<I", buf, data_end)[0] != C:
        raise ValueError(f"fin de chunk attendue à {data_end:#x}")
    if type_ in ARRAYS:
        ch.is_array = True
        magic, count = struct.unpack_from("<2I", buf, p)
        assert magic == D
        p += 8
        ch.children = []
        for _ in range(count):
            c, p = _parse(buf, p)
            ch.children.append(c)
        assert struct.unpack_from("<I", buf, p)[0] == E
    elif type_ in CONTAINERS:
        ch.children = []
        while p < data_end and struct.unpack_from("<I", buf, p)[0] == A:
            c, p = _parse(buf, p)
            ch.children.append(c)
    else:
        # données brutes, sans le padding final
        raw = buf[p:data_end]
        ch.raw = raw
    return ch, end


def _write(ch, out):
    start = len(out)
    out += struct.pack("<5I", A, 0, ch.type, ch.flags, 1 if ch.desc is not None else 0)
    if ch.desc is not None:
        out += struct.pack("<I", len(ch.desc) + 1) + ch.desc + b"\0"
        out += b"\0" * _pad(len(out))
    out += struct.pack("<I", B)
    if ch.is_array:
        out += struct.pack("<2I", D, len(ch.children))
        for c in ch.children:
            _write(c, out)
        out += struct.pack("<I", E)
    elif ch.children is not None:
        for c in ch.children:
            _write(c, out)
    else:
        out += ch.raw
        out += b"\0" * _pad(len(out))
    out += struct.pack("<I", C)
    struct.pack_into("<I", out, start + 4, len(out) - start)


# ---------------------------------------------------------------- colonnes

class Column:
    def __init__(self, chunk, nrows):
        self.chunk = chunk
        self.name = chunk.name
        self.dtype = struct.unpack("<I", chunk.child(0x21).raw[:4])[0]
        self.nrows = nrows
        self.values = self._decode()
        self.dirty = False

    def _decode(self):
        vals = self.chunk.child(0x22)
        raw = vals.raw if vals else b""
        n, t = self.nrows, self.dtype
        if t == T_INT:
            return list(struct.unpack_from(f"<{n}i", raw))
        if t == T_FLOAT:
            return list(struct.unpack_from(f"<{n}f", raw))
        if t == T_BYTE:
            return list(struct.unpack_from(f"<{n}b", raw))
        if t == T_SHORT:
            return list(struct.unpack_from(f"<{n}H", raw))
        if t == T_BOOL:
            return [(raw[i >> 3] >> (i & 7)) & 1 for i in range(n)]
        blob = self.chunk.child(0x23)
        data = blob.raw[4:] if blob else b""
        lens = struct.unpack_from(f"<{n}I", raw)
        res, off = [], 0
        if t == T_STR:
            for ln in lens:
                res.append(data[off:off + ln - 1].decode("utf-8", "replace") if ln else "")
                off += ln
            return res
        if t in (T_FLIST, T_ILIST):
            fmt = "f" if t == T_FLIST else "i"
            for ln in lens:
                res.append(list(struct.unpack_from(f"<{ln}{fmt}", data, off)))
                off += 4 * ln
            return res
        raise ValueError(f"type inconnu {t} pour {self.name}")

    @property
    def editable(self):
        return self.dtype in (T_INT, T_FLOAT, T_BYTE, T_SHORT, T_BOOL, T_STR)

    def coerce(self, v):
        """Convertit une saisie utilisateur ; lève ValueError si invalide."""
        t = self.dtype
        if t == T_STR:
            return str(v)
        if t == T_FLOAT:
            return float(str(v).replace(",", "."))
        iv = int(float(str(v).replace(",", ".")))
        lo, hi = {T_INT: (-2**31, 2**31 - 1), T_BYTE: (-128, 127),
                  T_SHORT: (0, 65535), T_BOOL: (0, 1)}[t]
        if not lo <= iv <= hi:
            raise ValueError(f"{self.name} : valeur {iv} hors limites [{lo}, {hi}]")
        return iv

    def encode(self):
        t, v = self.dtype, self.values
        vals = self.chunk.child(0x22)
        if t == T_INT:
            vals.raw = struct.pack(f"<{len(v)}i", *v)
        elif t == T_FLOAT:
            vals.raw = struct.pack(f"<{len(v)}f", *v)
        elif t == T_BYTE:
            vals.raw = struct.pack(f"<{len(v)}b", *v)
        elif t == T_SHORT:
            vals.raw = struct.pack(f"<{len(v)}H", *v)
        elif t == T_BOOL:
            b = bytearray(len(vals.raw))
            for i, x in enumerate(v):
                if x:
                    b[i >> 3] |= 1 << (i & 7)
            vals.raw = bytes(b)
        elif t == T_STR:
            enc = [s.encode("utf-8") + b"\0" for s in v]
            vals.raw = struct.pack(f"<{len(v)}I", *[len(e) for e in enc])
            data = b"".join(enc)
            self.chunk.child(0x23).raw = struct.pack("<I", len(data)) + data
        else:
            raise ValueError("colonne non modifiable")


class Table:
    def __init__(self, chunk):
        self.chunk = chunk
        self.name = chunk.name
        self.nrows = struct.unpack("<I", chunk.child(0x11).raw[:4])[0]
        self._cols = None

    @property
    def columns(self):
        if self._cols is None:
            defs = self.chunk.child(0x12)
            self._cols = [Column(c, self.nrows) for c in defs.children]
        return self._cols

    def column(self, name):
        for c in self.columns:
            if c.name == name:
                return c
        return None


class Database:
    def __init__(self, path):
        self.path = path
        data = open(path, "rb").read()
        if data[:4] == b"\xff\xff\xff\xff":
            usize = struct.unpack_from("<I", data, 4)[0]
            raw = zlib.decompress(data[12:])
            assert len(raw) == usize, "taille décompressée incohérente"
        else:
            raw = data
        self.root, end = _parse(raw, 0)
        assert end == len(raw)
        self.tables = {}
        for t in self.root.child(0x01).children:
            tb = Table(t)
            self.tables[tb.name] = tb

    def to_bytes(self, compress=True):
        for tb in self.tables.values():
            if tb._cols:
                for c in tb._cols:
                    if c.dirty:
                        c.encode()
        out = bytearray()
        _write(self.root, out)
        raw = bytes(out)
        if not compress:
            return raw
        comp = zlib.compress(raw, 6)
        return struct.pack("<iII", -1, len(raw), len(comp)) + comp
