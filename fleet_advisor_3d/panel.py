"""Launcher and full-size EVE-style battle workspace."""
import wx
import wx.html2

from .webview import BattleWebView
from .fit_library import NativeFitLibrary


class FleetAdvisorPanel(wx.Panel):
    """Compact tab in pyfa's classic browser rail; expands to a usable EVE-styled workspace."""
    def __init__(self, parent, main_frame=None):
        super().__init__(parent)
        self.SetBackgroundColour(wx.Colour(7, 15, 21))
        self._workspace = None
        self.tabs = wx.Notebook(self)
        self.fleet = wx.Panel(self.tabs)
        self.battle = BattleWebView(self.tabs, open_workspace=self._open_workspace)
        self.pve = wx.html2.WebView.New(self.tabs)
        from pathlib import Path
        pve_path = Path(__file__).with_name("pve.html").resolve()
        self.pve.SetPage(pve_path.read_text(encoding="utf-8"), pve_path.as_uri())
        self.fit_library = NativeFitLibrary(self.tabs, main_frame) if main_frame is not None else None

        self.fleet.SetBackgroundColour(wx.Colour(7, 15, 21))
        fleet_sizer = wx.BoxSizer(wx.VERTICAL)
        fleet_title = wx.StaticText(self.fleet, label="EVE // КОМАНДНЫЙ ЦЕНТР")
        fleet_title.SetForegroundColour(wx.Colour(95, 211, 216))
        overview = wx.StaticText(
            self.fleet,
            label="Тактический обзор флота\n\nОткройте полноразмерную панель боя, чтобы вставить ссылку, загрузить киллмейлы и исследовать участников.\n\nСостав флота и сохранённые фиты не меняются автоматически.",
        )
        overview.SetForegroundColour(wx.Colour(183, 199, 207))
        self.open_btn = wx.Button(self.fleet, label="ОТКРЫТЬ ЦЕНТР БОЯ  ↗")
        self.open_btn.SetBackgroundColour(wx.Colour(20, 49, 59))
        self.open_btn.SetForegroundColour(wx.Colour(106, 220, 220))
        fleet_sizer.Add(fleet_title, 0, wx.ALL, 14)
        fleet_sizer.Add(overview, 0, wx.LEFT | wx.RIGHT | wx.BOTTOM, 14)
        fleet_sizer.Add(self.open_btn, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 12)
        self.fleet.SetSizer(fleet_sizer)
        self.tabs.AddPage(self.fleet, "EVE / Флот")
        self.tabs.AddPage(self.battle, "Разбор боя · SomRa")
        self.tabs.AddPage(self.pve, "PvE / Червоточины")
        if self.fit_library is not None:
            self.tabs.AddPage(self.fit_library, "Фиты / Pyfa hybrid")

        root = wx.BoxSizer(wx.VERTICAL)
        root.Add(self.tabs, 1, wx.EXPAND)
        self.SetSizer(root)
        self.open_btn.Bind(wx.EVT_BUTTON, self._open_workspace)

    def _open_workspace(self, event):
        if self._workspace is not None and self._workspace.IsShown():
            self._workspace.Raise()
            return
        self._workspace = wx.Frame(
            None, title="pyfa // АНАЛИЗ БОЯ EVE",
            size=(1320, 900), style=wx.DEFAULT_FRAME_STYLE,
        )
        self._workspace.SetMinSize((900, 640))
        self._workspace.SetBackgroundColour(wx.Colour(5, 12, 18))
        self.workspace_panel = BattleWebView(self._workspace, initial_report=self.battle._current_report)
        self._workspace.Bind(wx.EVT_CLOSE, self._close_workspace)
        self._workspace.Centre()
        self._workspace.Show()
        self._workspace.Maximize(True)

    def _close_workspace(self, event):
        self._workspace = None
        event.Skip()

    def show_battle(self, report):
        self.tabs.SetSelection(1)
        self.battle.show_battle(report)
        if self._workspace is not None and self._workspace.IsShown():
            self.workspace_panel.show_battle(report)
