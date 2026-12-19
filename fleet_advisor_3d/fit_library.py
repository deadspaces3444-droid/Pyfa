"""Hybrid browser fit library backed by Pyfa's native EFT importer and EOS database."""
from pathlib import Path
import re
from urllib.parse import parse_qs, urlparse

import wx
import wx.html2


class NativeFitLibrary(wx.Panel):
    """Render the static web client while routing explicit pyfa:// imports to Python."""

    MAX_IMPORT_CHARS = 200_000

    def __init__(self, parent, main_frame):
        super().__init__(parent)
        self.main_frame = main_frame
        self.web = wx.html2.WebView.New(self)
        layout = wx.BoxSizer(wx.VERTICAL)
        layout.Add(self.web, 1, wx.EXPAND)
        self.SetSizer(layout)
        self.web.Bind(wx.html2.EVT_WEBVIEW_NAVIGATING, self._on_navigating)
        web_root = Path(__file__).resolve().parent.parent / "web_client"
        html = (web_root / "index.html").read_text(encoding="utf-8")
        html = html.replace(
            '<script src="data/fitting-types.js"></script>',
            '<script>window.PYFA_DESKTOP=true;</script><script src="data/fitting-types.js"></script>',
        )
        self.web.SetPage(html, web_root.as_uri() + "/")

    def _on_navigating(self, event):
        url = event.GetURL()
        parsed = urlparse(url)
        if parsed.scheme == "file" or url == "about:blank":
            event.Skip()
            return
        if parsed.scheme == "pyfa" and parsed.netloc == "import":
            event.Veto()
            text = parse_qs(parsed.query, keep_blank_values=True, max_num_fields=4).get("eft", [""])[0]
            self._import_eft(text)
            return
        event.Veto()

    def _import_eft(self, text):
        if not text or len(text) > self.MAX_IMPORT_CHARS:
            wx.MessageBox("Текст EFT пустой или превышает допустимый размер.", "Импорт в Pyfa", wx.OK | wx.ICON_WARNING)
            return
        headers = re.findall(r"(?m)^\s*\[[^\]\r\n]+,\s*[^\]\r\n]+\]\s*$", text)
        if len(headers) != 1:
            wx.MessageBox("Нужно передать ровно один блок EFT вида [Корабль, Название].", "Импорт в Pyfa", wx.OK | wx.ICON_WARNING)
            return
        try:
            from service.port import Port
            import_type, fits = Port.importFitFromBuffer(text)
            if import_type != "EFT" or not fits:
                raise ValueError("Pyfa не распознал текст как EFT-fit.")
            if len(fits) != 1 or fits[0] is None or getattr(fits[0], "ship", None) is None:
                raise ValueError("Ожидался один корректный fit с кораблём.")
            self.main_frame._openAfterImport(list(fits))
            wx.MessageBox(
                "Fit «%s» импортирован через Python/EOS и открыт в Pyfa.\n\n"
                "Проверьте недостающие предметы и красные/пустые слоты." % fits[0].name,
                "Импорт в Pyfa", wx.OK | wx.ICON_INFORMATION,
            )
        except (KeyboardInterrupt, SystemExit):
            raise
        except Exception as exc:
            wx.MessageBox("Не удалось импортировать fit в Pyfa:\n%s" % exc, "Импорт в Pyfa", wx.OK | wx.ICON_ERROR)
