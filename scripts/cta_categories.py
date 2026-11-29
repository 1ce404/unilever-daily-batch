"""User 2026-11-29: reuse the three standard CTA arrow categories."""
STANDARD = ('戳链接-箭头', '戳直播间头像-箭头', '戳小黄车-箭头')
REMOVED = ('HC1127-戳链接-仅垂直向下', 'HC1127-戳链接-新版竖直向下',
           'LUX1117-简洁下单箭头', '具体机制以直播间为准')


def is_arrow(value):
    return isinstance(value, str) and any(word in value for word in ('箭头', '戳链接', '戳直播间', '戳小黄车'))


def validate_write(method, path, body):
    if method not in ('POST', 'PUT', 'PATCH') or not isinstance(body, dict):
        return
    if not path.startswith(('/resource/sticker', '/video-scripts', '/products/')):
        return
    def walk(value):
        if isinstance(value, list):
            for item in value:
                walk(item)
        elif isinstance(value, dict):
            for key, item in value.items():
                cats = item if key in ('categories', 'catalogs') and isinstance(item, list) else [item] if key in ('category', 'catalog') else []
                for cat in cats:
                    if isinstance(cat, str) and (is_arrow(cat) or cat in REMOVED) and cat not in STANDARD:
                        raise RuntimeError('CTA只允许复用标准分类，禁止临时/日期分类: ' + cat)
                walk(item)
    walk(body)
    prompt = body.get('prompt')
    if isinstance(prompt, str) and any(cat in prompt for cat in REMOVED[:3]):
        raise RuntimeError('产品提示词仍引用已删除的临时箭头分类')
    if method == 'POST' and path.rstrip('/') == '/resource/sticker':
        if is_arrow(body.get('name')) or any(is_arrow(cat) for cat in body.get('categories', [])):
            raise RuntimeError('CTA箭头直接复用已有资源，不重复登记或新建箭头记录')
