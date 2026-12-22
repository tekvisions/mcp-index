"""Read packed detail pages from the sharded gzip indexes."""
import pathlib, zlib
from release_pipeline import detail_func_name, detail_shard, load_pages


def output_root(built):
    built = pathlib.Path(built)
    nested = built / '.vercel/output'
    return nested if nested.is_dir() else built


def load(built):
    return load_pages(output_root(built))


def decode(built, slug):
    root = output_root(built)
    pages = load_pages(root)
    row = pages[slug]
    func = root / 'functions' / detail_func_name(detail_shard(slug))
    pack = (func / 'pages.bin').read_bytes()
    dictionary = (func / 'dictionary.bin').read_bytes()
    decoder = zlib.decompressobj(-15, zdict=dictionary)
    return decoder.decompress(pack[row['offset']:row['offset'] + row['length']])


def pages_and_body(built, text=False):
    pages = load(built)

    def body(slug):
        raw = decode(built, slug)
        return raw.decode() if text else raw

    return pages, body


def handler_path(built, slug):
    root = output_root(built)
    return root / 'functions' / detail_func_name(detail_shard(slug)) / 'index.js'
