"""Embedded EVE-style battle workspace with explicit load feedback."""
import json
import os
import threading
from pathlib import Path
import webbrowser

import wx
import wx.html2

from .zkillboard import load_report, normalize_report


class BattleWebView(wx.Panel):
    def __init__(self, parent, initial_report=None, open_workspace=None):
        super().__init__(parent)
        self._current_report = initial_report
        self._open_workspace_callback = open_workspace
        self._page_ready = False
        self.SetBackgroundColour(wx.Colour(7, 15, 21))
        self.SetForegroundColour(wx.Colour(213, 225, 232))

        self.url = wx.TextCtrl(
            self, value="https://br.evetools.org/br/6b25968fd10c72433bcb2e5e",
            style=wx.TE_PROCESS_ENTER | wx.BORDER_NONE,
        )
        self.url.SetBackgroundColour(wx.Colour(14, 26, 34))
        self.url.SetForegroundColour(wx.Colour(222, 234, 239))
        self.load_btn = wx.Button(self, label="ЗАГРУЗИТЬ БОЙ")
        self.report_btn = wx.Button(self, label="ПИЛОТЫ И КОМПЛЕКТАЦИЯ")
        self.demo_btn = wx.Button(self, label="ОФЛАЙН-ДЕМО")
        self.expand_btn = wx.Button(self, label="↗")
        self.expand_btn.SetToolTip("Открыть боевой центр в отдельном полноразмерном окне")
        for button in (self.load_btn, self.report_btn, self.demo_btn, self.expand_btn):
            button.SetBackgroundColour(wx.Colour(20, 49, 59))
            button.SetForegroundColour(wx.Colour(106, 220, 220))

        toolbar = wx.BoxSizer(wx.HORIZONTAL)
        toolbar.Add(self.url, 1, wx.EXPAND | wx.RIGHT, 8)
        toolbar.Add(self.load_btn, 0, wx.RIGHT, 6)
        toolbar.Add(self.report_btn, 0, wx.RIGHT, 6)
        toolbar.Add(self.demo_btn, 0, wx.RIGHT, 6)
        if self._open_workspace_callback is not None:
            toolbar.Add(self.expand_btn, 0)
        else:
            self.expand_btn.Hide()
        self.status = wx.StaticText(self, label="Вставьте ссылку zKillboard или EVE Tools и нажмите «Загрузить бой».")
        self.status.SetForegroundColour(wx.Colour(124, 173, 185))
        self.web = wx.html2.WebView.New(self)
        self.web.SetBackgroundColour(wx.Colour(7, 15, 21))

        root = wx.BoxSizer(wx.VERTICAL)
        root.Add(toolbar, 0, wx.EXPAND | wx.ALL, 10)
        root.Add(self.status, 0, wx.LEFT | wx.RIGHT | wx.BOTTOM, 10)
        root.Add(self.web, 1, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 8)
        self.SetSizer(root)

        self.web.Bind(wx.html2.EVT_WEBVIEW_LOADED, self._on_loaded)
        self.web.Bind(wx.html2.EVT_WEBVIEW_NAVIGATING, self._on_navigating)
        if hasattr(wx.html2, "EVT_WEBVIEW_ERROR"):
            self.web.Bind(wx.html2.EVT_WEBVIEW_ERROR, self._on_web_error)
        self.load_btn.Bind(wx.EVT_BUTTON, self._load)
        self.url.Bind(wx.EVT_TEXT_ENTER, self._load)
        self.report_btn.Bind(wx.EVT_BUTTON, self._show_report)
        self.demo_btn.Bind(wx.EVT_BUTTON, self._show_demo)
        self.expand_btn.Bind(wx.EVT_BUTTON, self._open_workspace)
        self._set_page(self._current_report)

    def _set_page(self, report=None):
        resource_dir = Path(os.path.dirname(__file__)).resolve()
        page = resource_dir / "template.html"
        script = resource_dir / "app.bundle.js"
        # Inline the report and bundle in one SetPage call. Some packaged WebViews reject RunScript
        # against local/file pages, leaving a loaded report stuck on the empty placeholder UI.
        html = page.read_text(encoding="utf-8")
        bundle = script.read_text(encoding="utf-8").replace("</script", "<\\/script")
        bootstrap = ""
        if report is not None:
            data = json.dumps(report, ensure_ascii=True).replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")
            bootstrap = "<script>window.__pyfaInitialReport=" + data + ";</script>"
        html = html.replace('<script src="app.bundle.js"></script>', bootstrap + "<script>" + bundle + "</script>")
        self._page_ready = False
        self.web.SetPage(html, resource_dir.as_uri() + "/")

    def _on_loaded(self, event):
        self._page_ready = True
        if self._current_report is None:
            self.status.SetLabel("ПАНЕЛЬ ГОТОВА · АНАЛИТИКА БОЯ EVE")
        else:
            self.status.SetLabel("Отчёт разобран: %s уничтожений · %s пилотов" % (
                self._current_report["summary"]["kill_count"],
                self._current_report["summary"]["participant_count"]))
        event.Skip()

    def _on_web_error(self, event):
        self.status.SetLabel("Не удалось открыть панель отчёта. Используйте «Офлайн-демо» или перезапустите pyfa.")
        event.Skip()

    def _on_navigating(self, event):
        url = event.GetURL()
        if url.startswith("file://") or url in ("about:blank",):
            event.Skip()
            return
        from urllib.parse import urlparse
        parsed = urlparse(url)
        host = (parsed.hostname or "").lower()
        if parsed.scheme == "https" and host in ("zkillboard.com", "br.evetools.org"):
            event.Veto()
            webbrowser.open(url)
        else:
            event.Veto()

    def _load(self, event):
        address = self.url.GetValue().strip()
        if not address:
            self.status.SetLabel("Сначала вставьте ссылку на бой.")
            self.url.SetFocus()
            return
        self.load_btn.Disable()
        self.load_btn.SetLabel("ЗАГРУЖАЮ…")
        self.status.SetLabel("Подключение к источнику и загрузка всех killmail…")
        def work():
            try:
                report, error = load_report(address), None
            except Exception as exc:
                report, error = None, str(exc)
            wx.CallAfter(self._loaded_report, report, error)
        threading.Thread(target=work, name="BattleReportLoader", daemon=True).start()

    def _loaded_report(self, report, error):
        self.load_btn.Enable()
        self.load_btn.SetLabel("ЗАГРУЗИТЬ БОЙ")
        if error:
            self.status.SetLabel("Загрузка не удалась: " + error)
            return
        self._current_report = report
        self.status.SetLabel("Загружено: %s уничтожений · %s пилотов" % (
            report["summary"]["kill_count"], report["summary"]["participant_count"]))
        self._set_page(report)

    def _show_report(self, event):
        if self._current_report is None:
            self.status.SetLabel("Сначала загрузите отчёт или откройте офлайн-демо.")
            return
        self.status.SetLabel("Открываю состав участников и сведения из киллмейлов…")
        self._set_page(self._current_report)

    def _show_demo(self, event):
        fixture = os.path.join(os.path.dirname(__file__), "fixtures", "offline-zkb.json")
        try:
            with open(fixture, "r", encoding="utf-8") as stream:
                raw = json.load(stream)
            report = normalize_report(raw, "synthetic-demo", "https://zkillboard.com/related/31002026/202612182000/")
        except Exception as exc:
            self.status.SetLabel("Не удалось открыть демо: " + str(exc))
            return
        self._current_report = report
        self.status.SetLabel("Офлайн-демо загружено · синтетические данные, не реальные участники боя")
        self._set_page(report)

    def show_battle(self, report):
        """Display an already-normalized report without changing saved fits or fleet roster."""
        self._current_report = report
        self.status.SetLabel("Отчёт готов к показу в панели pyfa.")
        self._set_page(report)

    def _open_workspace(self, event):
        if self._open_workspace_callback is not None:
            self._open_workspace_callback(event)
