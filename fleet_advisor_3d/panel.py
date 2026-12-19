"""Fleet advisor container: lightweight fleet view and embedded battle-report WebView."""
import wx

from .webview import BattleWebView


class FleetAdvisorPanel(wx.Panel):
    def __init__(self, parent):
        super().__init__(parent)
        self.tabs = wx.Notebook(self)
        self.fleet = wx.Panel(self.tabs)
        self.battle = BattleWebView(self.tabs)
        fleet_sizer = wx.BoxSizer(wx.VERTICAL)
        overview = wx.StaticText(self.fleet, label="Флот 3D · тактический обзор\n\nЗдесь будет визуализация состава флота после явного импорта.\nPyfa не изменяет автоматически сохранённые фиты или состав флота.")
        overview.SetForegroundColour(wx.Colour(190, 205, 214))
        fleet_sizer.Add(overview, 0, wx.ALL, 18)
        self.fleet.SetSizer(fleet_sizer)
        self.tabs.AddPage(self.fleet, "Флот 3D")
        self.tabs.AddPage(self.battle, "Разбор боя")
        root = wx.BoxSizer(wx.VERTICAL)
        root.Add(self.tabs, 1, wx.EXPAND)
        self.SetSizer(root)

    def show_battle(self, report):
        self.tabs.SetSelection(1)
        self.battle.show_battle(report)
