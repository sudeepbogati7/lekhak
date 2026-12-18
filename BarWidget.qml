import QtQuick
import Quickshell.Io
import qs.Commons
import qs.Ui

// Bar icon for Lekhak. Left click opens the dashboard; right click pauses or
// resumes. The popup lives in ui/Panel.qml, loaded beside the button the way
// Omarchy's clock hosts its calendar.
BarWidget {
  id: root
  moduleName: "sodeep.lekhak"
  implicitWidth: button.implicitWidth
  implicitHeight: button.implicitHeight

  readonly property string exe: Qt.resolvedUrl("bin/lekhak").toString().replace(/^file:\/\//, "")
  // Filled by the panel whenever it reads `lekhak status`.
  property var status: ({})
  readonly property bool paused: status.enabled === false

  Translations { id: strings; directory: Qt.resolvedUrl("i18n") }

  readonly property bool opened: panelLoader.item ? panelLoader.item.opened === true : false
  readonly property bool popoutSwitchClosing: panelLoader.item ? panelLoader.item.popoutSwitchClosing === true : false
  function open() { if (panelLoader.item) panelLoader.item.open() }
  function close() { if (panelLoader.item) panelLoader.item.close() }
  function togglePanel() { if (panelLoader.item) panelLoader.item.toggle() }
  function closeForPopoutSwitch() { if (panelLoader.item) panelLoader.item.closeForPopoutSwitch() }

  function injectPanel() {
    var target = panelLoader.item
    if (!target) return
    target.bar = root.bar
    target.anchorItem = button
    target.hostWidget = root
    target.exe = root.exe
  }

  onBarChanged: injectPanel()

  Loader {
    id: panelLoader
    active: true
    source: Qt.resolvedUrl("ui/Panel.qml")
    visible: false
    onLoaded: {
      root.injectPanel()
      Qt.callLater(root.injectPanel)
    }
  }

  // The floating "working…" pill, driven by `lekhak` through the hud() IPC call below.
  Loader {
    id: hudLoader
    active: true
    source: Qt.resolvedUrl("ui/Hud.qml")
  }

  IpcHandler {
    target: "sodeep.lekhak"
    function hud(payload: string): string {
      if (!hudLoader.item) return "not-ready"
      hudLoader.item.show(payload)
      return "ok"
    }
    function open(): void { root.open() }
    function close(): void { root.close() }
    function show(): void { root.open() }
    function hide(): void { root.close() }
    function toggle(): void { root.togglePanel() }
    function providers(): void { root.open(); if (panelLoader.item) panelLoader.item.showProviders() }
    function templates(): void { root.open(); if (panelLoader.item) panelLoader.item.page = "templates" }
  }

  WidgetButton {
    id: button
    anchors.fill: parent
    bar: root.bar
    text: "\u{F0D12}"
    opacity: root.paused ? 0.45 : 1
    tooltipText: root.paused ? strings.t("tooltipPaused") : strings.t("tooltip").arg(root.status.providerName || "AI")
    onPressed: function(mouseButton) {
      if (mouseButton === Qt.RightButton && panelLoader.item) panelLoader.item.setEnabled(root.paused)
      else root.togglePanel()
    }
  }
}
