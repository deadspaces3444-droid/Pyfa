"""Embedded EVE-style battle workspace with explicit load feedback."""
import base64
import json
import os
import re
import threading
import time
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
        self._browser_import = None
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
        if self._browser_import is not None:
            self._request_browser_payload()
            event.Skip()
            return
        if self._current_report is None:
            self.status.SetLabel("ПАНЕЛЬ ГОТОВА · АНАЛИТИКА БОЯ EVE")
        else:
            self.status.SetLabel("Отчёт разобран: %s уничтожений · %s пилотов" % (
                self._current_report["summary"]["kill_count"],
                self._current_report["summary"]["participant_count"]))
        event.Skip()

    def _on_web_error(self, event):
        if self._browser_import is not None:
            self._browser_import = None
            self._finish_load("Встроенный браузер не смог открыть zKillboard; проверьте доступ к сайту из Pyfa.")
        else:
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
        if self._browser_import is not None and parsed.scheme == "https" and host in ("zkillboard.com", "www.zkillboard.com"):
            event.Skip()
        elif parsed.scheme == "https" and host in ("zkillboard.com", "www.zkillboard.com", "br.evetools.org"):
            event.Veto()
            webbrowser.open(url)
        else:
            event.Veto()

    def _finish_load(self, message):
        self.load_btn.Enable()
        self.load_btn.SetLabel("ЗАГРУЗИТЬ БОЙ")
        self.status.SetLabel(message)

    def _request_browser_payload(self):
        """Fetch zKillboard API from its own origin to avoid cross-origin browser restrictions."""
        script = r"""(function(){
          var endpoint = %s;
          function publish(value){
            var encoded = btoa(unescape(encodeURIComponent(JSON.stringify(value))));
            document.body.textContent = 'PYFA_REPORT_START:' + encoded + ':PYFA_REPORT_END';
          }
          try {
            fetch(endpoint, {credentials:'same-origin', headers:{'Accept':'application/json'}})
              .then(function(response){return response.text().then(function(text){
                if(!response.ok) throw new Error('HTTP ' + response.status + ': ' + text.slice(0,300));
                try{return JSON.parse(text);}catch(e){throw new Error('zKillboard вернул не JSON: ' + text.slice(0,300));}
              });})
              .then(publish).catch(function(error){publish({pyfa_error:String(error)});});
          } catch(error) { publish({pyfa_error:String(error)}); }
        })();""" % json.dumps(self._browser_import["api_path"])
        self.status.SetLabel("Открыта страница zKillboard · получаю список киллмейлов из её origin…")
        try:
            started = self.web.RunScript(script)
        except Exception as exc:
            started = False
            detail = str(exc)
        else:
            detail = ""
        if not started:
            self._browser_import = None
            self._finish_load("Встроенный браузер не выполнил запрос к zKillboard API. " + detail)
            return
        wx.CallLater(250, self._read_browser_payload, 0)

    def _read_browser_payload(self, attempt):
        if self._browser_import is None:
            return
        try:
            source = self.web.GetPageSource() or ""
            match = re.search(r"PYFA_REPORT_START:([A-Za-z0-9+/=]+):PYFA_REPORT_END", source)
            if match:
                payload = json.loads(base64.b64decode(match.group(1)).decode("utf-8"))
                original_url = self._browser_import["url"]
                self._browser_import = None
                if isinstance(payload, dict) and payload.get("pyfa_error"):
                    self._finish_load("Ошибка запроса zKillboard из браузера: " + payload["pyfa_error"])
                    return
                self.status.SetLabel("Получены killmail ID/hash · загружаю полные записи из ESI…")
                def work():
                    try:
                        from .zkillboard import load_zkillboard_payload
                        raw = load_zkillboard_payload(original_url, payload)
                        report, error = normalize_report(raw, "zkillboard", original_url), None
                    except Exception as exc:
                        report, error = None, str(exc)
                    wx.CallAfter(self._loaded_report, report, error)
                threading.Thread(target=work, name="BrowserKillmailImport", daemon=True).start()
                return
        except Exception as exc:
            self._browser_import = None
            self._finish_load("Не удалось прочитать ответ zKillboard: " + str(exc))
            return
        if attempt >= 120:
            self._browser_import = None
            self._finish_load("zKillboard API не ответил за 30 секунд. Проверьте доступ к сайту.")
        else:
            wx.CallLater(250, self._read_browser_payload, attempt + 1)

    def _load(self, event):
        address = self.url.GetValue().strip()
        if not address:
            self.status.SetLabel("Сначала вставьте ссылку на бой.")
            self.url.SetFocus()
            return
        from urllib.parse import urlparse
        from .zkillboard import _safe_https
        try:
            parsed = _safe_https(address)
        except Exception as exc:
            self.status.SetLabel("Ссылка не принята: " + str(exc))
            return
        if (parsed.hostname or "").lower() in ("zkillboard.com", "www.zkillboard.com"):
            related = re.search(r"/related/(\d+)/(\d{12})", parsed.path)
            single = re.search(r"/kill/(\d+)", parsed.path)
            if related:
                api_path = "/api/related/%s/%s/" % related.groups()
            elif single:
                api_path = "/api/killID/%s/" % single.group(1)
            else:
                self.status.SetLabel("Используйте related-ссылку /related/system/time/ или /kill/id/.")
                return
            self._browser_import = {"url": address, "api_path": api_path}
            self.load_btn.Disable()
            self.load_btn.SetLabel("ЗАГРУЖАЮ…")
            self.status.SetLabel("Открываю zKillboard во встроенном браузере…")
            try:
                self.web.LoadURL(address)
            except Exception as exc:
                self._browser_import = None
                self._finish_load("Не удалось открыть zKillboard во встроенном браузере: " + str(exc))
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
