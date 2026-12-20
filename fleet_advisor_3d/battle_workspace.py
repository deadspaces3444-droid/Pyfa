"""Native wxPython battle-report workspace shared by the Pyfa tab and standalone desktop app.

This module is part of desktop Pyfa and is distributed under GPL-3.0-or-later.
Copyright (C) 2026 SomRa.
"""
import json
import threading
from pathlib import Path

import wx
from .zkillboard import load_report, normalize_report


class BattleWorkspace(wx.Panel):
    """Native report browser. All participant and kill data comes from loaded killmails."""

    def __init__(self, parent, initial_report=None):
        super().__init__(parent)
        self.report = None
        self.SetBackgroundColour(wx.Colour(8, 18, 26))
        self.SetForegroundColour(wx.Colour(220, 232, 238))

        self.url = wx.TextCtrl(self, style=wx.TE_PROCESS_ENTER)
        self.url.SetHint("Ссылка на отчёт EVE Tools или zKillboard")
        self.load_button = wx.Button(self, label="Загрузить отчёт")
        self.demo_button = wx.Button(self, label="Офлайн-демо")
        self.status = wx.StaticText(self, label="Вставьте ссылку на отчёт или загрузите офлайн-демо.")
        self.status.SetForegroundColour(wx.Colour(110, 190, 202))

        self.roster = wx.ListCtrl(self, style=wx.LC_REPORT | wx.BORDER_SIMPLE)
        for index, (heading, width) in enumerate((("Пилот", 190), ("Корабль", 160), ("Киллмейлы", 90), ("Потери", 70), ("Урон", 100))):
            self.roster.InsertColumn(index, heading, width=width)
        self.kills = wx.ListCtrl(self, style=wx.LC_REPORT | wx.BORDER_SIMPLE)
        for index, (heading, width) in enumerate((("Killmail", 100), ("Жертва", 180), ("Корабль", 160), ("Участники", 90))):
            self.kills.InsertColumn(index, heading, width=width)

        self.detail = wx.TextCtrl(self, style=wx.TE_MULTILINE | wx.TE_READONLY | wx.BORDER_NONE)
        self.detail.SetBackgroundColour(wx.Colour(12, 25, 34))
        self.detail.SetForegroundColour(wx.Colour(215, 228, 234))
        self.items = wx.TextCtrl(self, style=wx.TE_MULTILINE | wx.TE_READONLY | wx.BORDER_NONE)
        self.items.SetBackgroundColour(wx.Colour(12, 25, 34))
        self.items.SetForegroundColour(wx.Colour(215, 228, 234))

        top = wx.BoxSizer(wx.HORIZONTAL)
        top.Add(self.url, 1, wx.EXPAND | wx.RIGHT, 8)
        top.Add(self.load_button, 0, wx.RIGHT, 6)
        top.Add(self.demo_button, 0)
        left = wx.BoxSizer(wx.VERTICAL)
        left.Add(wx.StaticText(self, label="Участники (только данные отчёта)"), 0, wx.BOTTOM, 6)
        left.Add(self.roster, 1, wx.EXPAND)
        right = wx.BoxSizer(wx.VERTICAL)
        right.Add(wx.StaticText(self, label="Киллмейлы отчёта"), 0, wx.BOTTOM, 6)
        right.Add(self.kills, 1, wx.EXPAND)
        right.Add(wx.StaticText(self, label="Уничтожено / выпало"), 0, wx.TOP | wx.BOTTOM, 6)
        right.Add(self.items, 1, wx.EXPAND)
        content = wx.BoxSizer(wx.HORIZONTAL)
        content.Add(left, 1, wx.EXPAND | wx.RIGHT, 10)
        content.Add(right, 1, wx.EXPAND)
        root = wx.BoxSizer(wx.VERTICAL)
        root.Add(top, 0, wx.EXPAND | wx.ALL, 10)
        root.Add(self.status, 0, wx.LEFT | wx.RIGHT | wx.BOTTOM, 10)
        root.Add(content, 1, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 10)
        root.Add(wx.StaticText(self, label="Выберите пилота для сводки. Fit участника не восстанавливается из локальной библиотеки Pyfa."), 0, wx.LEFT | wx.RIGHT | wx.BOTTOM, 10)
        root.Add(self.detail, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 10)
        self.SetSizer(root)

        self.load_button.Bind(wx.EVT_BUTTON, self._load)
        self.url.Bind(wx.EVT_TEXT_ENTER, self._load)
        self.demo_button.Bind(wx.EVT_BUTTON, self._show_demo)
        self.roster.Bind(wx.EVT_LIST_ITEM_SELECTED, self._show_participant)
        self.kills.Bind(wx.EVT_LIST_ITEM_SELECTED, self._show_kill)
        if initial_report is not None:
            self.show_battle(initial_report)

    def _load(self, event):
        address = self.url.GetValue().strip()
        if not address:
            self.status.SetLabel("Сначала вставьте ссылку на отчёт.")
            return
        self._start_load(lambda: load_report(address), "Загрузка отчёта и киллмейлов…")

    def _start_load(self, loader, message):
        self.load_button.Disable()
        self.status.SetLabel(message)

        def work():
            try:
                report, error = loader(), None
            except Exception as exc:
                report, error = None, str(exc)
            wx.CallAfter(self._finish_load, report, error)

        threading.Thread(target=work, name="PyfaBattleReport", daemon=True).start()

    def _finish_load(self, report, error):
        self.load_button.Enable()
        if error:
            self.status.SetLabel("Не удалось загрузить отчёт: " + error)
            return
        self.show_battle(report)

    def _show_demo(self, event):
        fixture = Path(__file__).with_name("fixtures") / "offline-zkb.json"

        def loader():
            with fixture.open(encoding="utf-8") as stream:
                return normalize_report(json.load(stream), "synthetic-demo", "")

        self._start_load(loader, "Загрузка демонстрационного набора…")

    def show_battle(self, report):
        """Display a normalized report without modifying saved fits or fleet data."""
        self.report = report
        self.roster.DeleteAllItems()
        self.kills.DeleteAllItems()
        self.items.SetValue("")
        for pilot in report.get("participants", []):
            index = self.roster.InsertItem(self.roster.GetItemCount(), str(pilot.get("name", "Неизвестный пилот")))
            self.roster.SetItem(index, 1, str(pilot.get("ship", "Неизвестный корабль")))
            self.roster.SetItem(index, 2, str(pilot.get("kills", 0)))
            self.roster.SetItem(index, 3, str(pilot.get("losses", 0)))
            self.roster.SetItem(index, 4, str(pilot.get("damage", 0)))
        for kill in report.get("kills", []):
            index = self.kills.InsertItem(self.kills.GetItemCount(), str(kill.get("id", "?")))
            self.kills.SetItem(index, 1, str(kill.get("victim", {}).get("name", "Неизвестный пилот")))
            self.kills.SetItem(index, 2, str(kill.get("victim", {}).get("ship", "Неизвестный корабль")))
            self.kills.SetItem(index, 3, str(kill.get("attackers", 0)))
        summary = report.get("summary", {})
        self.status.SetLabel("Отчёт: %s киллмейлов · %s участников · источник: %s" % (
            summary.get("kill_count", len(report.get("kills", []))),
            summary.get("participant_count", len(report.get("participants", []))),
            report.get("source", "неизвестен")))
        self.detail.SetValue("Сведения строго по загруженным киллмейлам. Участнические фиты и стороны боя не выводятся, если источник их не содержит.")

    def _show_participant(self, event):
        if self.report is None:
            return
        index = event.GetIndex()
        pilot = self.report.get("participants", [])[index]
        self.detail.SetValue(
            "Пилот: {name}\nКорабль: {ship}\nКорпорация: {corp}\nАльянс: {alliance}\n"
            "Участие в киллмейлах: {kills} · Потери: {losses} · Урон по участникам: {damage}\n"
            "Источник фита: {fit_source} (killmail; комплект модулей может быть неполным)".format(
                name=pilot.get("name", "Неизвестно"), ship=pilot.get("ship", "Неизвестно"),
                corp=pilot.get("corp", "Без корпорации"), alliance=pilot.get("alliance", "Без альянса"),
                kills=pilot.get("kills", 0), losses=pilot.get("losses", 0),
                damage=pilot.get("damage", 0), fit_source=pilot.get("fit_source", "неизвестно")))

    def _show_kill(self, event):
        if self.report is None:
            return
        kill = self.report.get("kills", [])[event.GetIndex()]
        lines = []
        for key, title in (("destroyed", "Уничтожено"), ("dropped", "Выпало")):
            lines.append(title + ":")
            rows = kill.get("items", {}).get(key, [])
            lines.extend("  %s × %s" % (row.get("name", "Неизвестный предмет"), row.get("qty", 1)) for row in rows)
            if not rows:
                lines.append("  Данные отсутствуют в killmail")
        self.items.SetValue("\n".join(lines))
