"""Renders README.md the way GitHub would, so the plates can be judged in place."""

import os
import re

import markdown

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, ".."))

HEAD = """<!doctype html><html><head><meta charset="utf-8">
<style>
  body {{ margin:0; background:{bg}; color:{fg};
         font:16px/1.5 -apple-system,BlinkMacSystemFont,"Segoe UI",Helvetica,Arial,sans-serif; }}
  .wrap {{ max-width:1012px; margin:0 auto; padding:32px 32px 60px; }}
  h2 {{ font-size:1.5em; font-weight:600; margin:24px 0 16px; padding-bottom:.3em;
        border-bottom:1px solid {border}; line-height:1.25; }}
  p {{ margin:0 0 16px; }}
  img {{ max-width:100%; border-style:none; }}
  a {{ color:{link}; text-decoration:none; }}
  ul {{ padding-left:2em; margin:0 0 16px; }}
  li {{ margin:.25em 0; }}
  sub {{ font-size:.72em; color:{soft}; }}
</style></head><body><div class="wrap">
"""

THEMES = dict(
    light=dict(bg="#ffffff", fg="#1f2328", border="#d1d9e0", link="#0969da", soft="#59636e"),
    dark=dict(bg="#0d1117", fg="#e6edf3", border="#30363d", link="#4493f8", soft="#9198a1"),
)


def main():
    src = open(os.path.join(ROOT, "README.md")).read()
    body = markdown.markdown(src, extensions=["md_in_html"])
    body = body.replace('src="assets/', 'src="../assets/')
    body = body.replace('srcset="assets/', 'srcset="../assets/')
    for slug, t in THEMES.items():
        page = body
        if slug == "light":
            page = re.sub(r"<source[^>]*>", "", body)
        else:
            page = body.replace('media="(prefers-color-scheme: dark)"', 'media="all"')
        html = HEAD.format(**t) + page + "</div></body></html>"
        open(os.path.join(HERE, f"preview-{slug}.html"), "w").write(html)
    print("preview written")


if __name__ == "__main__":
    main()
