"""Жишээ растерийн (мөр, багана) индекс зүүн дээд булангаас эхэлнэ."""
from collections import Counter
from itertools import chain, groupby

DEM = [[5, 25, 70], [65, 90, 120], [8, 45, 99]]
COVER = [[41, 42, 21], [43, 43, 11], [41, 52, 43]]
HEIGHTS = [(0, 10, 10), (10, 30, 30), (30, 60, 60), (60, 100, 100), (100, 175, 175)]
CLASSES = {41: 4, 42: 4, 43: 4, 21: 2, 11: 1, 52: 5}


def shape(raster):
    if not raster or not raster[0] or any(len(row) != len(raster[0]) for row in raster):
        raise ValueError("Ижил урттай, хоосон биш мөрүүд шаардлагатай.")
    return len(raster), len(raster[0])


def make_raster(rows, cols, value):
    """Ижил утгатай, бие даасан мөр бүхий тор үүсгэнэ."""
    if min(rows, cols) <= 0:
        raise ValueError("Торны хэмжээ эерэг байна.")
    return [[value] * cols for _ in range(rows)]


def get_cell(raster, r, c):
    """Мөр, баганын огтлолцол дээрх утгыг уншина."""
    if r < 0 or c < 0:
        raise IndexError((r, c))
    return raster[r][c]


def rle_encode(raster):
    """Мөр дамнасан ижил утгуудыг [утга, тоо] хос болгоно."""
    shape(raster)
    return [[value, sum(1 for _ in run)] for value, run in groupby(chain.from_iterable(raster))]


def rle_decode(pairs, cols):
    """Хосуудыг задалж cols баганатай тор сэргээнэ."""
    if cols < 1 or any(not isinstance(n, int) or n < 1 for _, n in pairs):
        raise ValueError("Багана болон давталтын тоо эерэг бүхэл байна.")
    flat = [v for v, n in pairs for _ in range(n)]
    if len(flat) % cols:
        raise ValueError("Сүүлийн мөр дутуу байна.")
    return [flat[i:i + cols] for i in range(0, len(flat), cols)]


def compression_ratio(raster, pairs):
    """Анхны элементийн тоог кодолсон элементийн тоонд хуваана."""
    rows, cols = shape(raster)
    return rows * cols / (2 * len(pairs))


def quad_tree(raster, r0, c0, size):
    """Дээд зүүнээс эхлэн (утга, мөр, багана, талын урт) навчнуудыг буцаана."""
    rows, cols = shape(raster)
    if size < 1 or size & (size - 1) or min(r0, c0) < 0 or r0 + size > rows or c0 + size > cols:
        raise ValueError("2-ын зэрэг хэмжээтэй квадрат муж сонгоно уу.")

    def split(r, c, n):
        value = raster[r][c]
        if all(raster[i][j] == value for i in range(r, r+n) for j in range(c, c+n)):
            return [(value, r, c, n)]
        half = n // 2
        return [leaf for dr in (0, half) for dc in (0, half)
                for leaf in split(r + dr, c + dc, half)]

    return split(r0, c0, size)


def to_grayscale(r, g, b, method):
    """8 битийн RGB пикселийг сонгосон аргаар бүхэлтгэнэ."""
    if any(v < 0 or v > 255 for v in (r, g, b)):
        raise ValueError("RGB утга 0–255 байна.")
    values = {"luster": (max(r, g, b) + min(r, g, b)) / 2,
              "intensity": (r + g + b) / 3, "luma": .21*r + .72*g + .07*b}
    if method.lower() not in values:
        raise ValueError(method)
    return round(values[method.lower()])


def stretch(raster):
    """Утгыг 0–255 хүртэл сунгана. Тогтмол торонд бүгд 0 болно."""
    shape(raster)
    low, high = min(map(min, raster)), max(map(max, raster))
    return [[round(255*(v-low)/(high-low)) if high > low else 0 for v in row] for row in raster]


def reclassify_by_value(raster, lookup):
    """Хүснэгтэд байхгүй утгыг None (NoData) болгоно."""
    return [[lookup.get(v) for v in row] for row in raster]


def reclassify_by_range(raster, ranges):
    """Доод хилийг оруулж, дээд хилийг хасна. Сүүлийн дээд хил ба дан утгыг оруулна."""
    def classify(v):
        if v is not None:
            for i, (lo, hi, new) in enumerate(ranges):
                if lo <= v < hi or v == lo == hi or (i == len(ranges)-1 and v == hi):
                    return new
        return None
    return [[classify(v) for v in row] for row in raster]


def overlay_add(a, b):
    """Ижил тортой растеруудыг нэмнэ. Аль нэг нь NoData бол үр дүн NoData."""
    if shape(a) != shape(b):
        raise ValueError("Растеруудын хэмжээ зөрүүтэй.")
    return [[None if x is None or y is None else x+y for x, y in zip(ar, br)] for ar, br in zip(a, b)]


def area_by_class(raster, cell_size):
    """NoData-г алгасаж ангилал бүрийн талбайг проекцын нэгжийн квадратаар олно."""
    if cell_size <= 0:
        raise ValueError("Нүдний хэмжээ эерэг байна.")
    counts = Counter(v for row in raster for v in row if v is not None)
    return {k: n*cell_size**2 for k, n in counts.items()}


def forest(dem, cover):
    combined = overlay_add(reclassify_by_range(dem, HEIGHTS), reclassify_by_value(cover, CLASSES))
    return combined, [[None if v is None else int(v == 104) for v in row] for row in combined]


if __name__ == "__main__":
    sample = [[84,84,90,90], [88,93,93,93], [93,93,93,93], [87,87,87,94]]
    unique = [list(range(i, i+4)) for i in range(0,16,4)]
    pairs = rle_encode(sample)
    assert pairs == [[84,2],[90,2],[88,1],[93,7],[87,3],[94,1]]
    assert rle_decode(pairs,4) == sample and 2*len(rle_encode(unique)) == 32
    print("RLE:", pairs, "Харьцаа:", compression_ratio(sample, pairs))
    tree = [[1,1,2,3],[1,2,2,2],[3,3,4,4],[3,3,4,4]]
    for grid, n in [(tree,10),(make_raster(4,4,7),1),(unique,16)]:
        leaves = quad_tree(grid,0,0,4)
        assert len(leaves) == n and sum(s*s for _,_,_,s in leaves) == 16
    for rgb, expected in [((255,0,0),[128,85,54]),((0,0,0),[0]*3),((255,255,255),[255]*3)]:
        assert [to_grayscale(*rgb,m) for m in ("Luster","Intensity","Luma")] == expected
    assert stretch([[10,20],[30,40]]) == [[0,85],[170,255]]
    assert stretch([[8,8]]) == [[0,0]]
    assert reclassify_by_value([[1]],{}) == [[None]]
    assert forest([[59,60,99,100,176]], [[41]*5])[1] == [[0,1,1,0,None]]
    try:
        overlay_add([[1]], [[1,2]])
    except ValueError:
        pass
    else:
        raise AssertionError("Хэмжээг шалгана уу.")
    combined, mask = forest(DEM, COVER)
    assert area_by_class(mask,30) == {0:5400,1:2700}
    print("Нийлбэр:", combined, "Ойн маск:", mask, "Талбай (м²):", area_by_class(mask,30))
