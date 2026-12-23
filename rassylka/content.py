"""Shared text rule (п.5): NULL override = inherit the general text/attachments."""
from __future__ import annotations

import json
import os
import random
import re
import shutil
import uuid
from datetime import datetime

from . import spin
from .db import Repo, dt_str
from .gateway.base import MediaFile
from .posting import Post, classify
from .textfmt import to_plain

MEDIA = ("photo", "video")


class Content:
    def __init__(self, repo: Repo, files_dir: str):
        self.repo = repo
        self.files_dir = files_dir

    @property
    def detailed(self) -> bool:
        return self.repo.get("mode") == "detailed"

    # ---- general text
    def set_global_text(self, text: str):
        self.repo.set_global_text(text)

    # ---- per channel (only meaningful in detailed mode, data kept in simple mode)
    def channel_text(self, cid) -> tuple[str, bool]:
        texts, own = self.variants(cid)
        return texts[0], own

    def edit_channel_text(self, cid, text: str):
        # flag by the fact of editing, not by comparing strings
        self.set_variant(cid, 0, text)

    # ---- text variants: the same announcement in several wordings, sent in turn.
    # A variant has its own text or uses the text of another one: «as in variant N» (same tab) or, in a chat,
    # «general variant N» (follows the general text as it changes). Links: Repo.text_sources, src < 0 = general.
    def _stored(self, cid) -> list[str] | None:
        if cid:
            ch = self.repo.channel(cid)
            if ch is None or ch.text_override is None:
                return None
            return [ch.text_override] + self.repo.extra_variants("channel", cid)
        return [self.repo.global_post().text] + self.repo.extra_variants("global", 0)

    @staticmethod
    def _follow(links: dict, idx: int) -> int:
        """Follows «as in variant N» inside one tab; returns the end (an own variant or a general link)."""
        seen = {idx}
        while idx in links and links[idx] >= 0 and links[idx] not in seen:
            idx = links[idx]
            seen.add(idx)
        return idx

    def _general_texts(self) -> list[str]:
        raw = self._stored(None)
        links = self.repo.text_sources("global", 0)
        return [raw[min(self._follow(links, i), len(raw) - 1)] for i in range(len(raw))]

    def variants(self, cid=None) -> tuple[list[str], bool]:
        """(texts as they go out, own). cid=None/0 → general texts. A chat without its own text shows the general ones."""
        gen = self._general_texts()
        raw = self._stored(cid) if cid else None
        if raw is None:
            return gen, False
        links = self.repo.text_sources("channel", cid)
        out = []
        for i in range(len(raw)):
            j = self._follow(links, i)
            ref = links.get(j)
            if ref is not None and ref < 0:
                g = -ref - 1
                out.append(gen[g] if g < len(gen) else (raw[j] if j < len(raw) else ""))
            else:
                out.append(raw[j] if j < len(raw) else "")
        return out, True

    def text_choice(self, cid, idx: int) -> int | None:
        """None = own text, k >= 0 = «as in variant k», k < 0 = general variant -k-1."""
        if cid and self._stored(cid) is None:
            return -(idx + 1) if idx < len(self._general_texts()) else -1
        return self.repo.text_sources(*self.owner(cid)).get(idx)

    def _text_links(self, cid) -> dict:
        return self.repo.text_sources(*self.owner(cid))

    def _own_text(self, cid):
        """A chat gets its own list of variants, each still linked to the general one (nothing changes on screen)."""
        if cid and self._stored(cid) is None:
            gen = self._general_texts()
            self._save_variants(cid, list(gen))
            self.repo.set_text_sources("channel", cid, {i: -(i + 1) for i in range(len(gen))})

    def _save_variants(self, cid, texts: list[str]):
        texts = texts or [""]
        if cid:
            self.repo.update_channel(cid, text_override=texts[0])
            self.repo.set_extra_variants("channel", cid, texts[1:])
        else:
            self.repo.set_global_text(texts[0])
            self.repo.set_extra_variants("global", 0, texts[1:])

    def set_variant(self, cid, idx: int, text: str):
        """Edits a variant; a variant that used another text becomes own."""
        self._own_text(cid)
        raw = self._stored(cid)
        if not 0 <= idx < len(raw):
            return
        raw[idx] = text
        self._save_variants(cid, raw)
        links = self._text_links(cid)
        if links.pop(idx, None) is not None:
            self.repo.set_text_sources(*self.owner(cid), links)

    def set_text_source(self, cid, idx: int, src: int | None):
        """None → own text (starts from the text shown now), k → «as in variant k», k < 0 → general variant -k-1."""
        shown = self.variants(cid)[0]
        if not 0 <= idx < len(shown):
            return
        self._own_text(cid)
        owner = self.owner(cid)
        links = self.repo.text_sources(*owner)
        if src is not None and src < 0 and not cid:
            src = None
        if src is not None and src >= 0 and (src == idx or self._follow(links, src) == idx):
            src = None
        if src is None:
            if idx in links:
                raw = self._stored(cid)
                raw[idx] = shown[idx]
                self._save_variants(cid, raw)
            links.pop(idx, None)
        else:
            links[idx] = src
        self.repo.set_text_sources(*owner, links)

    def add_variant(self, cid, copy_from: int | None = 0, general: int | None = None) -> int:
        """A new variant: a copy of variant copy_from of this tab, empty (copy_from=None)
        or, in a chat, linked to general variant `general`."""
        shown = self.variants(cid)[0]
        if cid and (general is not None or self._stored(cid) is None):
            self._own_text(cid)
        raw = self._stored(cid)
        new = len(raw)
        if general is not None and cid:
            raw.append(self._general_texts()[general] if general < len(self._general_texts()) else "")
        else:
            raw.append(shown[copy_from] if copy_from is not None and 0 <= copy_from < len(shown) else "")
        self._save_variants(cid, raw)
        if general is not None and cid:
            links = self._text_links(cid)
            links[new] = -(general + 1)
            self.repo.set_text_sources("channel", cid, links)
        # pictures: from the chosen general variant, the copied variant, or the same as the previous one
        # (so a new variant never silently goes out without pictures)
        owner, own = self.media_owner(cid)
        if general is not None and cid:
            self._own_attachments(cid)
            src = self.repo.media_sources("channel", cid)
            src[new] = -(general + 1)
            self.repo.set_media_sources("channel", cid, src)
        elif not cid or own:
            src = self.repo.media_sources(*owner)
            prev = copy_from if copy_from is not None and 0 <= copy_from < new else new - 1
            src[new] = src.get(prev, prev)
            self.repo.set_media_sources(*owner, src)
        return new

    @staticmethod
    def _shift_links(links: dict, idx: int, general: bool = False) -> dict:
        """Links after variant idx was removed. general=True: idx is a general variant (only negative values move)."""
        out = {}
        for j, k in links.items():
            if general:
                out[j] = k + 1 if k < -(idx + 1) else k
                continue
            if j == idx:
                continue
            j2 = j - 1 if j > idx else j
            out[j2] = k if k < 0 else (k - 1 if k > idx else k)
        return out

    # ---- own names of variants («Вариант 1» can be called «Для кафе»); empty = the default «Вариант N»
    @staticmethod
    def _names_key(cid) -> str:
        return f"variant_names_{cid or 0}"

    def variant_names(self, cid) -> list[str]:
        try:
            raw = json.loads(self.repo.get(self._names_key(cid)) or "[]")
        except ValueError:
            raw = []
        n = len(self.variants(cid or None)[0])
        return [str(x) for x in raw[:n]] + [""] * (n - len(raw[:n]))

    def set_variant_name(self, cid, idx: int, name: str):
        names = self.variant_names(cid)
        if not 0 <= idx < len(names):
            return
        names[idx] = " ".join((name or "").split())[:40]
        while names and not names[-1]:
            names.pop()
        self.repo.set(self._names_key(cid), json.dumps(names, ensure_ascii=False) if names else "")

    def _drop_variant_name(self, cid, idx: int):
        names = self.variant_names(cid)
        if 0 <= idx < len(names):
            names.pop(idx)
            while names and not names[-1]:
                names.pop()
            self.repo.set(self._names_key(cid), json.dumps(names, ensure_ascii=False) if names else "")

    def remove_variant(self, cid, idx: int):
        shown, _ = self.variants(cid)
        if len(shown) <= 1 or not 0 <= idx < len(shown):
            return
        self._drop_variant_name(cid, idx)
        self._drop_from_posts(cid, idx)
        if not cid:
            self._detach_general_variant(idx)
            shown, _ = self.variants(None)
        self._own_text(cid)
        owner = self.owner(cid)
        links = self.repo.text_sources(*owner)
        raw = self._stored(cid)
        # variants that used the text of the removed one keep that text as their own
        up = links.get(idx)
        for j, k in list(links.items()):
            if k == idx:
                if up is None:
                    raw[j] = shown[j]
                    del links[j]
                else:
                    links[j] = up
        raw.pop(idx)
        self._save_variants(cid, raw)
        self.repo.set_text_sources(*owner, self._shift_links(links, idx))
        owner_m, own = self.media_owner(cid)
        if not cid or own:
            self._drop_media_variant(owner_m, idx)

    def _drop_from_posts(self, cid, idx: int):
        """One-off posts that wait with the number of a variant: the numbers after the removed one move; a post
        with the removed one gets the next in turn."""
        for r in self.repo.active_runs(cid or None):
            if r.want_variant is None or (not cid and self._stored(r.channel_id) is not None):
                continue
            if r.want_variant >= idx:
                self.repo.update_run(r.id, want_variant=None if r.want_variant == idx else r.want_variant - 1)

    def _detach_general_variant(self, idx: int):
        """General variant idx goes away: chats that used it keep its text and pictures as their own."""
        gen = self._general_texts()
        for ch in self.repo.channels():
            if ch.text_override is not None:
                links = self.repo.text_sources("channel", ch.id)
                raw = self._stored(ch.id)
                changed = False
                for j, k in list(links.items()):
                    if k == -(idx + 1):
                        if j < len(raw):
                            raw[j] = gen[idx]
                        del links[j]
                        changed = True
                if changed:
                    self._save_variants(ch.id, raw)
                self.repo.set_text_sources("channel", ch.id, self._shift_links(links, idx, general=True))
            if ch.has_own_attachments:
                src = self.repo.media_sources("channel", ch.id)
                for j, k in list(src.items()):
                    if k == -(idx + 1):
                        t_owner, t_idx = self._media_target(("global", 0), idx)
                        self.repo.clear_attachments("channel", ch.id, j)
                        self.repo.copy_attachments(*t_owner, "channel", ch.id, variant=t_idx, to_variant=j)
                        del src[j]
                self.repo.set_media_sources("channel", ch.id, self._shift_links(src, idx, general=True))

    def _drop_media_variant(self, owner, idx: int):
        src = self.repo.media_sources(*owner)
        up = src.get(idx)
        # variants that used the pictures of the removed one get their own copy of them
        if up is None:
            for j, k in list(src.items()):
                if k == idx:
                    self.repo.copy_attachments(*owner, *owner, variant=idx, to_variant=j)
                    del src[j]
        else:
            for j, k in list(src.items()):
                if k == idx:
                    src[j] = up
        for a in self.repo.attachments(*owner, idx):
            self._delete_attachment(a.id)
        self.repo.ex("UPDATE attachment SET variant=variant-1 WHERE owner_type=? AND owner_id=? AND variant>?", *owner, idx)
        self.repo.set_media_sources(*owner, self._shift_links(src, idx))

    def set_channel_caption_mode(self, cid, on: bool):
        self.repo.update_channel(cid, caption_mode_override=int(on))

    # ---- pictures: each text variant has its own files or uses those of another variant
    # (in a chat also «general pictures of variant N»: a negative source, see Repo.media_sources)
    def media_owner(self, cid):
        """((owner_type, owner_id), own): a chat uses the general files until it gets its own list."""
        if cid:
            ch = self.repo.channel(cid)
            if ch and ch.has_own_attachments:
                return ("channel", cid), True
        return ("global", 0), False

    def owner(self, cid):
        return ("channel", cid) if cid else ("global", 0)

    def _n_variants(self, owner) -> int:
        if owner[0] == "channel":
            return len(self.variants(owner[1])[0])
        return len(self.variants(None)[0])

    def _media_target(self, owner, idx: int):
        """(owner, variant) whose own files variant idx shows (follows the links, never loops)."""
        src = self.repo.media_sources(*owner)
        seen = {idx}
        while idx in src:
            nxt = src[idx]
            if nxt < 0:
                if owner[0] == "channel":
                    return self._media_target(("global", 0), -nxt - 1)
                break
            if nxt in seen:
                break
            seen.add(nxt)
            idx = nxt
        return owner, idx

    def _resolve(self, owner, idx: int) -> int:
        return self._media_target(owner, idx)[1]

    def media_choice(self, cid, idx: int) -> int | None:
        """None = own pictures, k >= 0 = «as in variant k», k < 0 = general pictures of variant -k-1."""
        owner, own = self.media_owner(cid)
        if cid and not own:
            return -((idx if idx < self._n_variants(("global", 0)) else 0) + 1)
        return self.repo.media_sources(*owner).get(idx)

    def set_media_source(self, cid, idx: int, src: int | None):
        """None → own pictures (start from those shown now), k → «as in variant k», k < 0 → general variant -k-1."""
        if cid:
            self._own_attachments(cid)
        owner = self.owner(cid)
        cur = self.repo.media_sources(*owner)
        if src is not None and src < 0 and not cid:
            src = None
        if src is not None and src >= 0 and (src == idx or self._media_target(owner, src) == (owner, idx)):
            src = None
        if src is None:
            if idx in cur:
                t_owner, t_idx = self._media_target(owner, idx)
                if not self.repo.attachments(*owner, idx):
                    self.repo.copy_attachments(*t_owner, *owner, variant=t_idx, to_variant=idx)
            cur.pop(idx, None)
        else:
            cur[idx] = src
        self.repo.set_media_sources(*owner, cur)

    def attachments_for(self, cid, idx: int = 0):
        """(files, own) that variant idx of this chat (cid=None → general) sends."""
        owner, own = self.media_owner(cid)
        if owner == ("global", 0) and idx >= self._n_variants(owner):
            idx = 0  # a chat with more own text variants than the general ones: pictures of variant 1
        t_owner, t_idx = self._media_target(owner, idx)
        return self.repo.attachments(*t_owner, t_idx), own

    def channel_attachments(self, cid, idx: int = 0):
        return self.attachments_for(cid, idx)

    def _own_attachments(self, cid):
        """A chat gets its own list of pictures, each variant still showing the general ones."""
        ch = self.repo.channel(cid)
        if not ch.has_own_attachments:
            n_gen = self._n_variants(("global", 0))
            n = len(self.variants(cid)[0])
            self.repo.clear_attachments("channel", cid)
            self.repo.set_media_sources("channel", cid, {i: -((i if i < n_gen else 0) + 1) for i in range(n)})
            self.repo.update_channel(cid, has_own_attachments=1)

    def _own_variant_media(self, cid, variant: int) -> dict:
        """Before a chat changes the files of a variant: the variant gets its own copy of what it shows.
        Returns {old attachment id: new id}."""
        self._own_attachments(cid)
        owner = ("channel", cid)
        src = self.repo.media_sources(*owner)
        if variant not in src:
            return {}
        t_owner, t_idx = self._media_target(owner, variant)
        old = [a.id for a in self.repo.attachments(*t_owner, t_idx)]
        self.repo.clear_attachments("channel", cid, variant)
        self.repo.copy_attachments(*t_owner, *owner, variant=t_idx, to_variant=variant)
        del src[variant]
        self.repo.set_media_sources(*owner, src)
        return dict(zip(old, [a.id for a in self.repo.attachments(*owner, variant)]))

    def has_own(self, cid) -> bool:
        """The chat has its own text or pictures somewhere (not just links to the general ones)."""
        ch = self.repo.channel(cid)
        if ch is None:
            return False
        if ch.text_override is not None:
            links = self.repo.text_sources("channel", cid)
            for i in range(len(self._stored(cid))):
                ref = links.get(self._follow(links, i))
                if ref is None or ref >= 0:  # ends at a text of its own
                    return True
        if ch.has_own_attachments:
            n = len(self.variants(cid)[0])
            if any(self._media_target(("channel", cid), i)[0][0] == "channel" for i in range(n)):
                return True
        return False

    def add_file(self, cid, src_path: str, variant: int = 0) -> int:
        """cid=None/0 → general attachments. Copies the file into the app data folder."""
        if cid:
            self._own_variant_media(cid, variant)
        os.makedirs(self.files_dir, exist_ok=True)
        name = os.path.basename(src_path)
        dst = os.path.join(self.files_dir, f"{uuid.uuid4().hex[:10]}_{name}")
        shutil.copy2(src_path, dst)
        kind = classify(name)
        return self.repo.add_attachment(*self.owner(cid), dst, kind, name, os.path.getsize(dst), variant,
                                        self.pick_of(self.repo.attachments(*self.owner(cid), variant))
                                        if kind in MEDIA else 0)

    # ---- random pictures: the variant has several photos / videos and only some of them go each time
    # (like {a|b|c} in the text). Files (documents) always go.
    @staticmethod
    def pick_of(rows) -> int:
        return max((a.pick or 0 for a in rows if a.kind in MEDIA), default=0)

    def set_pick(self, cid, variant: int, n: int):
        """n random photos / videos of this variant each time; 0 — all of them."""
        if cid:
            self._own_variant_media(cid, variant)
        self.repo.set_pick(*self.owner(cid), variant, int(n))

    def pick_files(self, rows, rng: random.Random | None = None) -> list:
        """The files that go this time, in their usual order. A picture whose file was deleted is not drawn while
        there are others."""
        media = [a for a in rows if a.kind in MEDIA]
        n = self.pick_of(rows)
        if not n or n >= len(media):
            return list(rows)
        there = [a for a in media if os.path.isfile(a.file_path)] or media
        ids = {a.id for a in (rng or random.Random()).sample(there, min(n, len(there)))}
        return [a for a in rows if a.kind not in MEDIA or a.id in ids]

    def _delete_attachment(self, att_id):
        row = self.repo.one("SELECT * FROM attachment WHERE id=?", att_id)
        self.repo.remove_attachment(att_id)
        if row and not self.repo.file_in_use(row.file_path):
            try:
                os.remove(row.file_path)
            except OSError:
                pass

    def remove_file(self, cid, att_id, variant: int = 0):
        if cid:
            row = self.repo.one("SELECT * FROM attachment WHERE id=?", att_id)
            v = variant if row is None or row.owner_type != "global" else variant
            att_id = self._own_variant_media(cid, v).get(att_id, att_id)
            row = self.repo.one("SELECT * FROM attachment WHERE id=?", att_id)
            if row is None or (row.owner_type, row.owner_id) != ("channel", cid):
                return
        self._delete_attachment(att_id)

    def move_file(self, cid, from_idx: int, to_idx: int, variant: int = 0):
        if cid:
            self._own_variant_media(cid, variant)
        ids = [a.id for a in self.repo.attachments(*self.owner(cid), variant)]
        if not (0 <= from_idx < len(ids) and 0 <= to_idx < len(ids)):
            return
        ids.insert(to_idx, ids.pop(from_idx))
        self.repo.reorder_attachments(ids)

    def remove_channel(self, cid):
        """The chat leaves the list with its texts, files (those no one else uses), schedule and journal."""
        files = self.repo.attachments("channel", cid, None)
        for r in self.repo.runs(cid):
            files += self.repo.attachments("run", r.id)
        self.repo.set(self._names_key(cid), "")
        self.repo.remove_channel(cid)
        for path in {a.file_path for a in files}:
            if not self.repo.file_in_use(path):
                try:
                    os.remove(path)
                except OSError:
                    pass

    # ---- manual overrides of the rule
    def apply_global_to_channel(self, cid):
        self.repo.set(self._names_key(cid), "")
        self.repo.clear_attachments("channel", cid)
        self.repo.set_extra_variants("channel", cid, [])
        self.repo.set_text_sources("channel", cid, {})
        self.repo.update_channel(cid, text_override=None, caption_mode_override=None, has_own_attachments=0)

    def channels_with_own(self, text=True, attachments=True):
        return [ch for ch in self.repo.channels() if self.has_own(ch.id)
                and ((text and ch.text_override is not None) or (attachments and ch.has_own_attachments))]

    def apply_global_to_all(self, text: bool = True, attachments: bool = True):
        for ch in self.repo.channels():
            if text:
                self.repo.set(self._names_key(ch.id), "")
                self.repo.update_channel(ch.id, text_override=None, caption_mode_override=None)
                self.repo.set_extra_variants("channel", ch.id, [])
                self.repo.set_text_sources("channel", ch.id, {})
            if attachments:
                self.repo.clear_attachments("channel", ch.id)
                self.repo.update_channel(ch.id, has_own_attachments=0)

    # ---- templates: a saved announcement (text + files) to put into any variant later.
    # A template's files are attachment rows of owner 'template' pointing to the same stored files,
    # so a file stays on disk while a template still uses it.
    @staticmethod
    def default_template_name(text: str) -> str:
        line = next((ln.strip() for ln in to_plain(text).splitlines() if ln.strip()), "")
        line = re.sub(r"^[^\w«\"(]+", "", line)  # leading emoji, bullets
        return (line[:40].rstrip() + "…") if len(line) > 40 else line

    def save_template(self, name: str, cid=None, variant: int = 0) -> int:
        """Saves variant `variant` of this tab (cid=None → general) as a template; a template with the same name is
        replaced. Returns its id."""
        texts = self.variants(cid or None)[0]
        variant = variant if 0 <= variant < len(texts) else 0
        files, _ = self.attachments_for(cid or None, variant)
        name = (name or "").strip() or self.default_template_name(texts[variant]) or "—"
        old = self.repo.template_by_name(name)
        if old:
            tid = old.id
            olds = self.repo.attachments("template", tid)
            self.repo.update_template(tid, name=name, text=texts[variant])
        else:
            tid, olds = self.repo.add_template(name, texts[variant]), []
        for a in files:
            self.repo.add_attachment("template", tid, a.file_path, a.kind, a.name, a.size, 0, a.pick)
        for a in olds:
            self._delete_attachment(a.id)
        return tid

    def apply_template(self, tid, cid=None, variant: int = 0, files: bool = True) -> bool:
        """Puts the template's text (and files) into variant `variant` of this tab, replacing what was there."""
        t = self.repo.template(tid)
        if t is None:
            return False
        self.set_variant(cid or None, variant, t.text)
        if files:
            self._replace_variant_files(cid or None, variant, self.repo.attachments("template", tid))
        self.repo.update_template(tid, uses=(t.uses or 0) + 1,
                                  used_at=dt_str(datetime.now()))
        return True

    def _replace_variant_files(self, cid, variant: int, files):
        if cid:
            self._own_variant_media(cid, variant)
        else:
            self.set_media_source(None, variant, None)
        owner = self.owner(cid)
        old = self.repo.attachments(*owner, variant)
        for a in files:
            self.repo.add_attachment(*owner, a.file_path, a.kind, a.name, a.size, variant, a.pick)
        for a in old:
            self._delete_attachment(a.id)

    def rename_template(self, tid, name: str) -> bool:
        name = (name or "").strip()
        other = self.repo.template_by_name(name) if name else None
        if not name or (other and other.id != tid):
            return False
        self.repo.update_template(tid, name=name)
        return True

    def delete_template(self, tid):
        for a in self.repo.attachments("template", tid):
            self._delete_attachment(a.id)
        self.repo.remove_template(tid)

    # ---- what will actually be sent
    @staticmethod
    def media_files(rows) -> list[MediaFile]:
        return [MediaFile(a.file_path, a.kind, a.name or os.path.basename(a.file_path), a.size or 0) for a in rows]

    def effective_post(self, cid, variant: int = 0) -> Post:
        """The post with all its pictures (which of them go is drawn in post_for_send)."""
        g = self.repo.global_post()
        ch = self.repo.channel(cid) if cid else None
        text, caption = g.text, bool(g.caption_mode)
        atts, _ = self.attachments_for(cid if ch and self.detailed else None, variant)
        if ch and self.detailed:
            if ch.text_override is not None:
                text = ch.text_override
            if ch.caption_mode_override is not None:
                caption = bool(ch.caption_mode_override)
        return Post(text=text, attachments=self.media_files(atts), caption_mode=caption)

    def send_variants(self, cid) -> list[str]:
        """Texts that can go to this chat (as they are sent: general ones in simple mode)."""
        texts, _ = self.variants(cid if self.detailed else None)
        return texts

    def next_variant(self, cid, rng: random.Random | None = None) -> int:
        """Which variant this chat gets next: in turn (neighbouring chats start from different ones) or at random.
        Empty variants are skipped."""
        texts = self.send_variants(cid)
        usable = [i for i, t in enumerate(texts) if to_plain(t).strip()] or [0]
        if len(usable) == 1:
            return usable[0]
        if self.repo.get("variant_order") == "random":
            return (rng or random.Random()).choice(usable)
        ch = self.repo.channel(cid)
        if ch.last_variant is None:
            pos = self.repo.channel_position(cid)
            return usable[pos % len(usable)]
        later = [i for i in usable if i > ch.last_variant]
        return later[0] if later else usable[0]

    def upcoming_variants(self, cid, n: int) -> list[int] | None:
        """Which variants the next n posts of this chat get (in-turn order; None when picked at random or when
        there is only one usable variant)."""
        texts = self.send_variants(cid)
        usable = [i for i, t in enumerate(texts) if to_plain(t).strip()] or [0]
        if len(usable) == 1 or self.repo.get("variant_order") == "random" or n <= 0:
            return None
        first = self.next_variant(cid)
        k = usable.index(first)
        return [usable[(k + j) % len(usable)] for j in range(n)]

    def post_for_send(self, cid, rng: random.Random | None = None, variant: int | None = None,
                      files: list[str] | None = None) -> tuple[Post, int]:
        """The post exactly as it goes out: chosen variant, substitutions resolved, random pictures drawn.
        files: the paths drawn by an earlier attempt that sent only a part. Returns (post, variant)."""
        texts = self.send_variants(cid) if cid else self.variants(None)[0]
        idx = variant if variant is not None and 0 <= variant < len(texts) else (
            self.next_variant(cid, rng) if cid else 0)
        post = self.effective_post(cid, idx)
        post.text = spin.spin(texts[idx], rng)
        rows, _ = self.attachments_for(cid if cid and self.detailed else None, idx)
        same = [a for a in rows if a.file_path in files] if files else []
        post.attachments = self.media_files(same or self.pick_files(rows, rng))
        return post, idx

    # ---- one-off posts (runs with `extra`): a variant of the chat or a text and files of their own
    def run_post(self, cid, text: str, rows) -> Post:
        return Post(text=text, attachments=self.media_files(rows), caption_mode=self.effective_post(cid).caption_mode)

    def post_for_run(self, run, rng: random.Random | None = None, partial: dict | None = None) -> tuple[Post, int | None]:
        """The post of this publication as it goes out. partial: what an earlier attempt has already sent of it.
        Returns (post, variant); the variant is None for a text of its own."""
        p = partial or {}
        if run.own_text is not None:
            post, variant = self.run_post(run.channel_id, spin.spin(run.own_text, rng),
                                          self.repo.attachments("run", run.id)), None
        else:
            want = p.get("variant") if partial else run.want_variant
            post, variant = self.post_for_send(run.channel_id, rng, want, p.get("files"))
        if partial:
            post.text = p.get("text", post.text)
        return post, variant

    def variant_plan(self, cid, runs) -> dict[int, int]:
        """{run id: variant} for the waiting publications of one chat, as far as it is known now (in turn; nothing for
        a random order or a text of its own)."""
        runs = sorted(runs, key=lambda r: r.planned_at)
        n = len(self.send_variants(cid))
        out = {r.id: r.want_variant for r in runs
               if r.own_text is None and r.want_variant is not None and 0 <= r.want_variant < n}
        turn = [r for r in runs if r.own_text is None and r.id not in out]
        out.update({r.id: v for r, v in zip(turn, self.upcoming_variants(cid, len(turn)) or [])})
        return out

    def set_run_files(self, run_id, paths: list[str]):
        """Exactly these files, in this order; new ones are copied into the app's folder."""
        old = {a.file_path: a for a in self.repo.attachments("run", run_id)}
        ids = []
        for path in dict.fromkeys(paths):
            if path in old:
                ids.append(old.pop(path).id)
            elif os.path.isfile(path):
                os.makedirs(self.files_dir, exist_ok=True)
                name = os.path.basename(path)
                dst = os.path.join(self.files_dir, f"{uuid.uuid4().hex[:10]}_{name}")
                shutil.copy2(path, dst)
                ids.append(self.repo.add_attachment("run", run_id, dst, classify(name), name, os.path.getsize(dst)))
        for a in old.values():
            self._delete_attachment(a.id)
        self.repo.reorder_attachments(ids)

    def tidy_run_files(self):
        """Files of one-off posts that are over (sent, skipped, failed) are not needed any more."""
        for a in self.repo.q("SELECT a.id FROM attachment a LEFT JOIN run r ON r.id=a.owner_id WHERE a.owner_type='run'"
                             " AND (r.id IS NULL OR r.status NOT IN ('planned','rescheduled'))"):
            self._delete_attachment(a.id)

    def longest_post(self, cid) -> Post:
        """For the length check: the longest variant with the longest substitutions."""
        texts = self.send_variants(cid) if cid else self.variants(None)[0]
        posts = []
        for i, t in enumerate(texts):
            p = self.effective_post(cid, i)
            p.text = spin.longest(t)
            posts.append(p)
        # the one that goes over its limit the most (a caption under pictures has a smaller limit)
        from .posting import check
        return max(posts, key=lambda p: (lambda n, lim, ok: n - lim)(*check(p, False)))
