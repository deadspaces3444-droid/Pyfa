"""wx.html2 WebView adapter for safe, embedded battle-report analysis."""
import json
import os
import threading
import webbrowser

import wx
import wx.html2

from .zkillboard import BattleReportError, load_report


class BattleWebView(wx.Panel):
    def __init__(self, parent):
        super().__init__(parent)
        self._pending = None
        self._current_report = None
        self._page_ready = False
        self.web = wx.html2.WebView.New(self)
        self.url = wx.TextCtrl(self, value="https://br.evetools.org/br/6b25968fd10c72433bcb2e5e", style=wx.TE_PROCESS_ENTER)
        self.load_btn = wx.Button(self, label="Загрузить отчёт о бое")
        self.participants_btn = wx.Button(self, label="Участники и сведения о фите")
        bar = wx.BoxSizer(wx.HORIZONTAL)
        bar.Add(self.url, 1, wx.EXPAND | wx.RIGHT, 6)
        bar.Add(self.load_btn, 0, wx.RIGHT, 6)
        bar.Add(self.participants_btn, 0)
        sizer = wx.BoxSizer(wx.VERTICAL)
        sizer.Add(bar, 0, wx.EXPAND | wx.ALL, 7)
        sizer.Add(self.web, 1, wx.EXPAND)
        self.SetSizer(sizer)
        self.web.Bind(wx.html2.EVT_WEBVIEW_LOADED, self._on_loaded)
        self.web.Bind(wx.html2.EVT_WEBVIEW_NAVIGATING, self._on_navigating)
        self.load_btn.Bind(wx.EVT_BUTTON, self._load)
        self.url.Bind(wx.EVT_TEXT_ENTER, self._load)
        self.participants_btn.Bind(wx.EVT_BUTTON, self._show_pending)
        self._set_page()

    def _set_page(self):
        base = os.path.abspath(os.path.join(os.path.dirname(__file__), "template.html"))
        self.web.LoadURL("file://" + base.replace(os.sep, "/"))

    def _on_loaded(self, event):
        self._page_ready = True
        if self._current_report is not None:
            self._inject(self._current_report)
            self._pending = None
        event.Skip()

    def _on_navigating(self, event):
        url = event.GetURL()
        if url.startswith("file://") or url in ("about:blank",):
            event.Skip()
            return
        # Only user-requested HTTPS URLs on the explicitly allowed EVE report hosts leave the WebView.
        from urllib.parse import urlparse
        p = urlparse(url)
        host = (p.hostname or "").lower()
        if p.scheme == "https" and (host == "zkillboard.com" or host == "br.evetools.org"):
            event.Veto()
            webbrowser.open(url)
        else:
            event.Veto()

    def _load(self, event):
        address = self.url.GetValue().strip()
        self.load_btn.Disable()
        self.load_btn.SetLabel("Загружаю…")
        def work():
            try:
                report, error = load_report(address), None
            except Exception as exc:
                report, error = None, str(exc)
            wx.CallAfter(self._loaded_report, report, error)
        threading.Thread(target=work, name="BattleReportLoader", daemon=True).start()

    def _loaded_report(self, report, error):
        self.load_btn.Enable()
        self.load_btn.SetLabel("Загрузить отчёт о бое")
        if error:
            wx.MessageBox(error, "Battle report", wx.OK | wx.ICON_WARNING, self)
            return
        self._current_report = report
        self._pending = report
        if self._page_ready:
            self._inject(report)
            self._pending = None

    def show_battle(self, report):
        """Show an already-normalized report; does not alter fits or fleet roster."""
        self._current_report = report
        self._pending = report
        if self._page_ready:
            self._inject(report)
            self._pending = None

    def _show_pending(self, event):
        if self._current_report is None:
            wx.MessageBox("Сначала загрузите отчёт о бое по ссылке выше.", "pyfa", wx.OK | wx.ICON_INFORMATION, self)
            return
        if self._page_ready:
            self._inject(self._current_report)
        else:
            self._pending = self._current_report

    def _inject(self, report):
        payload = json.dumps(report, ensure_ascii=False).replace("\\", "\\\\").replace("'", "\\'")
        self.web.RunScript("if(window.pyfaShowBattle){window.pyfaShowBattle(JSON.parse('%s'));}" % payload)


# Public alias kept for the main frame integration.
WebView = BattleWebView
