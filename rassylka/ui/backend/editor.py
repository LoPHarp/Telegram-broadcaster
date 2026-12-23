"""The announcement editor: text variants, pictures and files, preview, test message, templates."""
from __future__ import annotations

import os
import random
from datetime import datetime

from PySide6.QtCore import Property, QObject, QUrl, Slot

from ... import errors, posting, spin
from ...db import dt_parse
from .common import Signals, file_url, fmt_size


class EditorPart(Signals):
    @Property("QVariantMap", notify=Signals.editorChanged)
    def editor(self):
        return self._editor

    # ------------------------------------------------------------------ editor (п.5, 7)
    def _editor_cid(self):
        return self._selected if (self._tab == "channel" and self._selected and self.mode == "detailed") else 0

    def refresh_editor(self):
        cid = self._editor_cid()
        g = self.repo.global_post()
        texts, own_text = self.content.variants(cid or None)
        self._variant = max(0, min(self._variant, len(texts) - 1))
        text = texts[self._variant]
        atts, own_atts = self.content.attachments_for(cid or None, self._variant)
        if cid:
            ch = self.repo.channel(cid)
            caption = bool(ch.caption_mode_override) if ch.caption_mode_override is not None else bool(g.caption_mode)
        else:
            ch, own_atts = None, False
            caption = bool(g.caption_mode)
        # text and pictures of this variant: own ones, «as in variant N» (only variants with their own can be
        # picked) or, in a chat, those of a general variant (key < -1: general variant -key-2)
        n_gen = len(self.content.variants(None)[0]) if cid else 0
        v = self._variant

        def options(choice, own_key, as_key, gen_key, gen_one):
            opts = [{"key": -1, "label": self.t(own_key)}] + [
                {"key": j, "label": self.t(as_key, j + 1)} for j in range(len(texts))
                if j != v and choice(cid or None, j) is None]
            # «из общего варианта» без номера — тот, что подставляется сам (с тем же номером); остальные — с номером
            opts += [{"key": -(g + 2), "label": self.t(gen_one) if n_gen == 1 or g == min(v, n_gen - 1) else self.t(gen_key, g + 1)}
                     for g in range(n_gen)]
            return opts

        def key(c):  # content: None own, k ≥ 0, k < 0 general → UI: -1 own, k, -(g+2) general
            return -1 if c is None else (c if c >= 0 else c - 1)

        def hint(c, as_key, gen_key, gen_one):
            if c is None:
                return ""
            if c >= 0:
                return self.t(as_key, c + 1)
            return self.t(gen_one) if n_gen == 1 or -c - 1 == min(v, n_gen - 1) else self.t(gen_key, -c)

        text_c = self.content.text_choice(cid or None, v)
        media_c = self.content.media_choice(cid or None, v)
        text_opts = options(self.content.text_choice, "text_src_own", "text_src_as", "text_src_gen", "text_src_gen1")
        media_opts = options(self.content.media_choice, "media_own", "media_as", "media_gen", "media_gen1")
        add_opts = [{"key": "empty", "label": self.t("add_variant_empty")}] + [
            {"key": f"copy:{j}", "label": self.t("add_copy", j + 1)} for j in range(len(texts))] + [
            {"key": f"gen:{g}", "label": self.t("add_gen1") if n_gen == 1 else self.t("add_gen", g + 1)}
            for g in range(n_gen)]
        has_spin = spin.has_spin(text)
        post = self.content.effective_post(cid or None, self._variant)
        post.text, post.caption_mode = spin.longest(text) if has_spin else text, caption
        n, lim, ok = posting.check(post, self.engine.premium)
        shown = spin.spin(text, random.Random(self._preview_seed)) if has_spin else text
        att_rows = [{"id": a.id, "url": file_url(a.file_path), "kind": a.kind, "name": a.name or os.path.basename(a.file_path),
                     "size": fmt_size(a.size or 0), "missing": not os.path.isfile(a.file_path)} for a in atts]
        pick = self.content.pick_of(atts)
        n_media = sum(1 for a in att_rows if a["kind"] in ("photo", "video"))
        # the preview shows one of the possible posts: the same dice as for the substitutions of the text
        drawn = {a.id for a in self.content.pick_files(atts, random.Random(self._preview_seed))}
        media = [a for a in att_rows if a["kind"] in ("photo", "video") and a["id"] in drawn]
        docs = [a for a in att_rows if a["kind"] == "document"]
        from ...textfmt import to_html
        self._editor = {
            "isChannel": bool(cid), "channelTitle": ch.title if ch else "",
            "text": text, "ownText": own_text, "ownAtts": own_atts, "caption": caption,
            "canRevert": bool(cid and self.content.has_own(cid)),
            "textFrom": key(text_c), "textOptions": text_opts,
            "textHint": hint(text_c, "text_hint_as", "text_hint_gen", "text_hint_gen1"),
            "mediaHint": hint(media_c, "media_shared_hint", "media_hint_gen", "media_hint_gen1"),
            "addOptions": add_opts,
            "count": n, "limit": lim, "tooLong": n > lim, "atts": att_rows,
            "variant": self._variant, "variants": len(texts), "spin": has_spin,
            "variantNames": self.content.variant_names(cid or None),
            "mediaFrom": key(media_c), "mediaOptions": media_opts,
            "combos": spin.count(text) if has_spin else 1,
            "captionLimit": posting.CAPTION_LIMIT_PREMIUM if self.engine.premium else posting.CAPTION_LIMIT,
            "deletePrevious": bool(ch.delete_previous) if ch else False,
            "previewHtml": to_html(shown.strip()), "media": media, "docs": docs,
            "previewEmpty": not text.strip() and not att_rows,
            "missing": sum(1 for a in att_rows if a["missing"]),
            "time": datetime.now().strftime("%H:%M"),
            # how many random pictures go each time (0 — all), and the choices for the list
            "pick": pick if pick < n_media else 0, "mediaCount": n_media,
            "pickOptions": [{"key": 0, "label": self.t("pick_all")}] + [
                {"key": k, "label": self.t("pick_one") if k == 1 else self.plural("pick_n", k)} for k in range(1, n_media)],
            # what stayed after «as in the general variant» was changed to «own»: a copy that can be cleared at once
            "copiedMedia": self._copied.get(("media", cid, v), "") if att_rows and media_c is None else "",
            "copiedText": self._copied.get(("text", cid, v), "") if text.strip() and text_c is None else "",
        }
        self.editorChanged.emit()

    @Slot(QObject)
    def attachHighlighter(self, qdoc):
        from ..highlight import MarkupHighlighter
        doc = qdoc.textDocument() if hasattr(qdoc, "textDocument") else None
        if doc is not None:
            self._highlighter = MarkupHighlighter(doc)

    @Slot(str)
    def editText(self, text):
        cid = self._editor_cid()
        cur = self._editor.get("text")
        if text == cur:
            return
        self.content.set_variant(cid or None, self._variant, text)
        self._copied.pop(("text", cid, self._variant), None)
        self.refresh_editor()
        if cid:
            self.refresh_channels()

    # ---- text variants
    @Slot(int)
    def setVariant(self, i):
        if i != self._variant:
            self._variant = i
            self.refresh_editor()
            self.editorReset.emit()

    @Slot()
    def addVariant(self):
        self.addVariantFrom(f"copy:{self._variant}")

    @Slot(str)
    def addVariantFrom(self, how):
        """«empty», «copy:N» (variant N of this tab) or «gen:N» (general variant N, in a chat)."""
        cid = self._editor_cid()
        kind, _, n = how.partition(":")
        if kind == "gen" and cid:
            self._variant = self.content.add_variant(cid, general=int(n))
        else:
            self._variant = self.content.add_variant(cid or None, int(n) if kind == "copy" else None)
        self.refresh_editor()
        self.editorReset.emit()
        if cid:
            self.refresh_channels()

    @Slot(int, str)
    def renameVariant(self, i, name):
        """The own name of a variant tab; an empty name brings back «Вариант N»."""
        self.content.set_variant_name(self._editor_cid() or None, i, name)
        self.refresh_editor()

    @Slot(int)
    def removeVariant(self, i):
        cid = self._editor_cid()
        self.content.remove_variant(cid or None, i)
        if self._variant >= i:
            self._variant = max(0, self._variant - 1)
        self._copied.clear()  # the numbers of the variants have moved
        self.refresh_editor()
        self.editorReset.emit()

    @staticmethod
    def _choice(k):
        """UI key → content choice: -1 own, k ≥ 0 variant k, -(g+2) general variant g."""
        return None if k == -1 else (k if k >= 0 else k + 1)

    @Slot(int)
    def setMediaFrom(self, k):
        cid = self._editor_cid()
        was = self._editor.get("mediaHint", ""), self._shown_files(cid)
        self.content.set_media_source(cid or None, self._variant, self._choice(k))
        self._note_copy("media", cid, k, was[0] and was[1] and was[1] == self._shown_files(cid))
        self.refresh_editor()
        if cid:
            self.refresh_channels()

    @Slot(int)
    def setTextFrom(self, k):
        cid = self._editor_cid()
        shared = self._editor.get("textHint", "")
        self.content.set_text_source(cid or None, self._variant, self._choice(k))
        self._note_copy("text", cid, k, shared)
        self.refresh_editor()
        self.editorReset.emit()
        if cid:
            self.refresh_channels()

    # ---- «own» starts from a copy of what was shown: say so and let it be cleared in one click
    def _shown_files(self, cid) -> list:
        return [a.file_path for a in self.content.attachments_for(cid or None, self._variant)[0]]

    def _note_copy(self, what, cid, k, copied):
        key = (what, cid, self._variant)
        if k == -1 and copied:
            self._copied[key] = "copy"
        else:
            self._copied.pop(key, None)

    @Slot(str)
    def keepCopied(self, what):
        """«Оставить»: the copied pictures (text) are what the user wants to start from."""
        self._copied.pop((what, self._editor_cid(), self._variant), None)
        self.refresh_editor()

    @Slot(str)
    def clearCopied(self, what):
        """«Начать с пустого»: the copy goes, the general variant keeps its own."""
        cid = self._editor_cid()
        self._copied.pop((what, cid, self._variant), None)
        if what == "media":
            for a in self.content.attachments_for(cid or None, self._variant)[0]:
                self.content.remove_file(cid, a.id, self._variant)
        else:
            self.content.set_variant(cid or None, self._variant, "")
        self.refresh_editor()
        self.editorReset.emit()
        self.refresh_channels()

    @Slot(int)
    def setPick(self, n):
        """How many random pictures of this variant go each time; 0 — all of them."""
        self.content.set_pick(self._editor_cid(), self._variant, max(0, n))
        self.refresh_editor()

    @Slot()
    def reshufflePreview(self):
        self._preview_seed += 1
        self.refresh_editor()

    @Slot(bool)
    def setCaptionMode(self, on):
        cid = self._editor_cid()
        if cid:
            self.content.set_channel_caption_mode(cid, on)
        else:
            self.repo.set_global_caption_mode(on)
        self.refresh_editor()

    @Slot("QVariantList")
    def addFiles(self, urls):
        cid = self._editor_cid()
        for u in urls:
            path = QUrl(u).toLocalFile() if isinstance(u, str) and u.startswith("file:") else (
                u.toLocalFile() if isinstance(u, QUrl) else str(u))
            if path and os.path.isfile(path):
                self.content.add_file(cid, path, self._variant)
                self._copied.pop(("media", cid, self._variant), None)
        self.refresh_editor()
        self.refresh_channels()

    @Slot(int)
    def removeAttachment(self, att_id):
        self.content.remove_file(self._editor_cid(), att_id, self._variant)
        self.refresh_editor()
        self.refresh_channels()

    @Slot(int, int)
    def moveAttachment(self, a, b):
        self.content.move_file(self._editor_cid(), a, b, self._variant)
        self.refresh_editor()

    @Slot()
    def applyGeneral(self):
        cid = self._editor_cid()
        if cid:
            self.content.apply_global_to_channel(cid)
            self.refresh_editor()
            self.editorReset.emit()
            self.refresh_channels()

    @Slot(result="QVariantMap")
    def ownInfo(self):
        own = self.content.channels_with_own()
        return {"count": len(own), "names": ", ".join(c.title for c in own)}

    @Slot(bool, bool)
    def applyAll(self, text, atts):
        self.content.apply_global_to_all(text, atts)
        self.refresh_editor()
        self.editorReset.emit()
        self.refresh_channels()

    @Slot(bool)
    def setDeletePrevious(self, on):
        cid = self._editor_cid()
        if cid:
            self.repo.update_channel(cid, delete_previous=int(on))
            self.refresh_editor()
            self.refresh_channels()

    @Slot()
    def sendTest(self):
        self.spawn(self._send_test())

    async def _send_test(self):
        cid = self._editor_cid() or None
        try:
            await self.engine.send_test(cid, self._variant)
            self.toast.emit(self.t("test_sent"), "info")
            self.postSent.emit()
        except errors.SendError as e:
            self.toast.emit(self.t("test_failed", self._err_text(e.code, max(1, e.seconds // 60), str(e))), "error")
        except Exception as e:
            self.toast.emit(self.t("test_failed", str(e)), "error")

    @Slot(str, int, result="QVariantMap")
    def spinGroupAt(self, text, pos):
        return spin.group_at(text, pos) or {}

    # ------------------------------------------------------------------ шаблоны объявлений
    @Property("QVariant", notify=Signals.templatesChanged)
    def templates(self):
        return self._templates

    def refresh_templates(self):
        from ...textfmt import to_plain
        out = []
        for t in self.repo.templates():
            files = self.repo.attachments("template", t.id)
            plain = " ".join(to_plain(t.text).split())
            when = dt_parse(t.used_at or t.created_at) if (t.used_at or t.created_at) else None
            out.append({"id": t.id, "name": t.name, "preview": plain[:160] + ("…" if len(plain) > 160 else ""),
                        "files": len(files), "filesText": self.plural("tpl_files", len(files)) if files else "",
                        "thumb": next((QUrl.fromLocalFile(a.file_path).toString() for a in files
                                       if a.kind == "photo" and os.path.isfile(a.file_path)), ""),
                        "when": self.t("tpl_used" if t.used_at else "tpl_created", when.strftime("%d.%m.%Y")) if when else "",
                        "empty": not plain and not files})
        if out != self._templates:
            self._templates = out
            self.templatesChanged.emit()

    @Slot(result="QVariantMap")
    def templateDraft(self):
        """What «Сохранить как шаблон» starts from: the suggested name and what goes in."""
        cid = self._editor_cid()
        texts = self.content.variants(cid or None)[0]
        text = texts[min(self._variant, len(texts) - 1)]
        files, _ = self.content.attachments_for(cid or None, self._variant)
        return {"name": self.content.default_template_name(text), "variant": self._variant + 1,
                "variants": len(texts), "files": len(files), "empty": not text.strip() and not files}

    @Slot(str, result=bool)
    def templateExists(self, name):
        return self.repo.template_by_name(name) is not None if name.strip() else False

    @Slot(str)
    def saveTemplate(self, name):
        cid = self._editor_cid()
        tid = self.content.save_template(name, cid or None, self._variant)
        self.refresh_templates()
        t = self.repo.template(tid)
        self.toast.emit(self.t("tpl_saved", t.name), "info")

    @Slot(int, bool)
    def applyTemplate(self, tid, as_new):
        """Into the variant open now (replacing its text and files) or into a new variant."""
        t = self.repo.template(tid)
        if t is None:
            return
        cid = self._editor_cid()
        if as_new:
            self._variant = self.content.add_variant(cid or None, None)
        self.content.apply_template(tid, cid or None, self._variant)
        self.refresh_templates()
        self.refresh_editor()
        self.editorReset.emit()
        self.refresh_channels()
        self.toast.emit(self.t("tpl_applied", t.name, self._variant + 1), "info")

    @Slot(int, str, result=bool)
    def renameTemplate(self, tid, name):
        ok = self.content.rename_template(tid, name)
        self.refresh_templates()
        return ok

    @Slot(int)
    def deleteTemplate(self, tid):
        self.content.delete_template(tid)
        self.refresh_templates()
