"""Launch the standalone native SomRa battle-analysis desktop application.

Usage from the Pyfa checkout: ``python -m fleet_advisor_3d.standalone``.
This application shares GPL-3.0-or-later components with desktop Pyfa.
"""
import wx

from .battle_workspace import BattleWorkspace


class BattleAppFrame(wx.Frame):
    def __init__(self):
        super().__init__(None, title="SomRa Battle Desk · EVE combat reports", size=(1180, 780))
        self.SetMinSize((900, 620))
        self.SetBackgroundColour(wx.Colour(8, 18, 26))
        panel = BattleWorkspace(self)
        layout = wx.BoxSizer(wx.VERTICAL)
        layout.Add(panel, 1, wx.EXPAND)
        self.SetSizer(layout)
        self.Centre()


def main():
    app = wx.App(False)
    frame = BattleAppFrame()
    frame.Show()
    app.MainLoop()


if __name__ == "__main__":
    main()
