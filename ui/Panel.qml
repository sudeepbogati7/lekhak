import QtQuick
import Quickshell
import qs.Commons
import qs.Commons as Commons
import qs.Ui

// Lekhak's popup: dashboard, providers and templates pages. All data comes
// from the `lekhak` CLI; nothing runs while the popup is closed.
Panel {
  id: root
  moduleName: "sodeep.lekhak"
  ipcTarget: "sodeep.lekhak"
  manageIpc: false

  property var anchorItem: null
  property var hostWidget: null
  readonly property var barIdentity: hostWidget || root

  property string exe: ""
  // dashboard | providers | templates
  property string page: "dashboard"
  property string range: "7"

  property var status: ({})
  property var stats: ({})
  property var cfg: ({})
  property var providers: []
  property bool detecting: false
  property string providerFocus: ""
  property string testResult: ""
  property bool testing: false
  property string errorText: ""
  property bool fieldFocused: false
  property string copiedTs: ""

  Commons.Translations { id: strings; directory: Qt.resolvedUrl("../i18n") }
  function t(key) { return strings.t(key) }
  function tn(key, n) { return strings.tn(key, n) }

  Cli { id: cli; exe: root.exe }

  // One status read at startup so the bar icon knows whether Lekhak is paused.
  onExeChanged: if (root.exe) cli.call(["status"], function(d) {
    if (d && d.summary) { root.status = d; if (root.hostWidget) root.hostWidget.status = d }
  })

  readonly property color fg: Commons.Color.popups.text
  readonly property color accent: Commons.Color.accent

  // A text field that loses its page while focused never reports losing focus.
  onPageChanged: root.fieldFocused = false

  function open() {
    root.fieldFocused = false
    root.page = "dashboard"
    root.errorText = ""
    refresh()
    root.controller.show()
  }
  function close() { root.controller.hide() }
  function toggle() { if (root.opened) root.close(); else root.open() }
  function switchPanel(direction) {
    if (root.bar && typeof root.bar.switchPanelFrom === "function")
      return root.bar.switchPanelFrom(root.barIdentity, direction)
    return false
  }

  function refresh() {
    cli.call(["status"], function(d) {
      if (d && d.summary) {
        root.status = d
        if (root.hostWidget) root.hostWidget.status = d
      }
    })
    cli.call(["config", "get"], function(d) { if (d && d.templates) root.cfg = d })
    loadStats()
  }

  function loadStats() {
    if (root.range === "7") { root.stats = root.status.summary || {}; cli.call(["stats", "--days", "7"], function(d) { if (d && d.daily) root.stats = d }) }
    else cli.call(["stats", "--days", root.range], function(d) { if (d && d.daily) root.stats = d })
  }

  function setRange(r) { root.range = r; loadStats() }

  function showProviders(focusId) {
    root.page = "providers"
    root.providerFocus = focusId || root.status.provider || "claude"
    root.testResult = ""
    detect()
  }

  function detect() {
    root.detecting = true
    cli.call(["detect"], function(d) {
      root.detecting = false
      if (d && d.providers) root.providers = d.providers
    })
  }

  function patchConfig(patch, after) {
    cli.call(["config", "set", JSON.stringify(patch)], function(d) {
      if (d && d.templates) root.cfg = d
      cli.call(["status"], function(s) {
        if (s && s.summary) { root.status = s; if (root.hostWidget) root.hostWidget.status = s }
        if (after) after()
      })
    })
  }

  function setEnabled(on) { root.patchConfig({ enabled: on }) }
  function setPreview(on) { root.patchConfig({ preview: on }) }
  function useProvider(id) { root.patchConfig({ provider: id }, root.detect) }

  function providerCfg(id) {
    var p = root.cfg.providers ? root.cfg.providers[id] : null
    return p || { models: [], keys: [] }
  }

  function setModels(id, models) {
    var patch = { providers: {} }
    patch.providers[id] = { models: models }
    root.patchConfig(patch)
  }

  function addKey(id, name, secret) {
    root.errorText = ""
    cli.call(["keys", "add", id, name || ""], function(d) {
      if (!d || !d.ok) root.errorText = (d && d.error) || "Couldn't add the key"
      root.refresh(); root.detect()
    }, secret)
  }
  function keyAction(action, id, keyId) {
    cli.call(["keys", action, id, keyId], function() { root.refresh(); root.detect() })
  }

  function runTest(id) {
    root.testing = true
    root.testResult = ""
    cli.call(["test", id], function(d) {
      root.testing = false
      root.testResult = d && d.ok
        ? root.t("prov.testOk").arg(d.seconds).arg(String(d.text || "").slice(0, 80))
        : String((d && d.error) || "Failed").slice(0, 200)
      root.refresh()
    })
  }

  function saveTemplates(list) { root.patchConfig({ templates: list }) }

  function copyText(text, ts) {
    Quickshell.execDetached(["wl-copy", "--type", "text/plain", "--", String(text)])
    root.copiedTs = String(ts)
  }

  function formatCount(n) {
    n = Number(n || 0)
    if (n >= 1000000) return Commons.I18n.formatNumber(n / 1000000, 1) + "M"
    if (n >= 10000) return Commons.I18n.formatNumber(Math.round(n / 1000)) + "K"
    if (n >= 1000) return Commons.I18n.formatNumber(n / 1000, 1) + "K"
    return Commons.I18n.formatNumber(n)
  }
  function formatMs(ms) {
    ms = Number(ms || 0)
    if (ms >= 60000) return Commons.I18n.formatNumber(Math.round(ms / 60000)) + "m"
    if (ms >= 10000) return Commons.I18n.formatNumber(Math.round(ms / 1000)) + "s"
    return Commons.I18n.formatNumber(ms / 1000, 1) + "s"
  }

  KeyboardPanel {
    id: panel
    anchorItem: root.anchorItem
    owner: root.barIdentity
    bar: root.bar
    open: root.opened
    centerOnBar: false
    heightLive: true
    focusTarget: panel.loadedContent
    contentWidth: panel.fittedContentWidth(Style.space(380))
    contentHeight: panel.fittedContentHeight(panel.loadedContentHeight, Style.space(640))

    content: PanelKeyCatcher {
      id: keys
      implicitHeight: pageLoader.item ? pageLoader.item.implicitHeight : Style.space(200)
      anchors.fill: parent
      blocked: root.fieldFocused
      onCloseRequested: {
        if (root.page !== "dashboard") root.page = "dashboard"
        else root.close()
      }
      onTabRequested: function(direction) { root.switchPanel(direction) }
      onTextKey: function(text) {
        if (root.page !== "dashboard") return
        if (text === "p" || text === "P") root.showProviders()
        else if (text === "t" || text === "T") root.page = "templates"
      }

      Flickable {
        id: scroller
        anchors.fill: parent
        contentWidth: width
        contentHeight: pageLoader.item ? pageLoader.item.implicitHeight : 0
        clip: true
        boundsBehavior: Flickable.StopAtBounds
        interactive: contentHeight > height

        Loader {
          id: pageLoader
          width: scroller.width
          source: root.page === "providers" ? "ProvidersPage.qml"
                : root.page === "templates" ? "TemplatesPage.qml"
                : "DashboardPage.qml"
          onLoaded: { item.host = root; scroller.contentY = 0 }
        }
      }
    }
  }
}
