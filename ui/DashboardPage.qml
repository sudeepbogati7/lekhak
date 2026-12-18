import QtQuick
import qs.Commons
import qs.Commons as Commons
import qs.Ui

Column {
  id: page
  property var host: null
  readonly property var st: host ? host.status : ({})
  readonly property var stats: host ? host.stats : ({})
  readonly property bool enabled_: st.enabled !== false
  spacing: Style.spacing.xxl

  // ---- Header: mark, name, state line, on/off.
  Item {
    width: parent.width
    height: Math.max(mark.height, power.implicitHeight)

    Rectangle {
      id: mark
      width: Style.space(40); height: width
      radius: Math.max(Style.cornerRadius, Style.space(8))
      color: Util.alpha(Commons.Color.accent, page.enabled_ ? 0.9 : 0.3)
      PlainLabel {
        anchors.centerIn: parent
        text: "\u{F0D12}"
        color: Commons.Color.background
        font.pixelSize: Style.font.iconLarge
      }
    }
    Column {
      anchors.left: mark.right
      anchors.leftMargin: Style.spacing.xl
      anchors.right: power.left
      anchors.rightMargin: Style.spacing.md
      anchors.verticalCenter: parent.verticalCenter
      spacing: Style.spacing.xxs
      PlainLabel { text: host ? host.t("name") : ""; font.pixelSize: Style.font.heading; font.bold: true }
      PlainLabel {
        width: parent.width
        opacity: 0.65
        font.pixelSize: Style.font.bodySmall
        text: !host ? "" : [
          !page.enabled_ ? host.t("status.paused") : (st.ready ? host.t("status.ready") : host.t("status.notReady")),
          st.providerName || "", st.model || ""
        ].filter(function(s) { return s }).join(" · ")
      }
    }
    ToggleSwitch {
      id: power
      anchors.right: parent.right
      anchors.verticalCenter: parent.verticalCenter
      checked: page.enabled_
      onToggled: host.setEnabled(!page.enabled_)
    }
  }

  // ---- Active provider card.
  Rectangle {
    width: parent.width
    height: provRow.implicitHeight + Style.spacing.xxl * 2
    radius: Style.cornerRadius
    color: provMouse.containsMouse ? Util.alpha(Commons.Color.accent, 0.18) : Util.alpha(Commons.Color.accent, 0.10)
    border.width: Style.spacing.hairline
    border.color: Util.alpha(Commons.Color.accent, 0.3)

    Row {
      id: provRow
      anchors.left: parent.left
      anchors.right: parent.right
      anchors.verticalCenter: parent.verticalCenter
      anchors.margins: Style.spacing.xxl
      spacing: Style.spacing.xl
      ProviderLogo { providerId: st.provider || ""; size: Style.space(36); anchors.verticalCenter: parent.verticalCenter }
      Column {
        width: parent.width - Style.space(36) - chev.width - parent.spacing * 2
        anchors.verticalCenter: parent.verticalCenter
        spacing: Style.spacing.xxs
        PlainLabel { text: st.providerName || ""; font.pixelSize: Style.font.title; font.bold: true }
        PlainLabel {
          width: parent.width
          opacity: 0.65
          font.pixelSize: Style.font.bodySmall
          text: !host ? "" : (st.model || "") + (st.keys > 0 ? " · " + host.tn("dash.keys", st.keys).arg(st.keys) : "")
        }
      }
      PlainLabel { id: chev; text: "\u{F0142}"; anchors.verticalCenter: parent.verticalCenter; opacity: 0.6; font.pixelSize: Style.font.icon }
    }
    MouseArea {
      id: provMouse
      anchors.fill: parent
      hoverEnabled: true
      cursorShape: Qt.PointingHandCursor
      onClicked: host.showProviders()
    }
  }

  // ---- Range selector.
  Row {
    width: parent.width
    spacing: Style.spacing.sm
    Repeater {
      model: [{ k: "7", l: "dash.days7" }, { k: "30", l: "dash.days30" }, { k: "all", l: "dash.all" }]
      Button {
        required property var modelData
        width: (page.width - Style.spacing.sm * 2) / 3
        text: host ? host.t(modelData.l) : ""
        selected: host && host.range === modelData.k
        bordered: true
        onClicked: host.setRange(modelData.k)
      }
    }
  }

  // ---- Stat tiles.
  Grid {
    width: parent.width
    columns: 2
    spacing: Style.spacing.lg
    readonly property real tileWidth: (width - spacing) / 2
    StatTile {
      width: parent.tileWidth
      icon: "\u{F140B}"; label: host ? host.t("dash.runs") : ""
      value: host ? host.formatCount(stats.runs) : "0"
      tint: 0.14
    }
    StatTile {
      width: parent.tileWidth
      icon: "\u{F0423}"; label: host ? host.t("dash.tokens") : ""
      value: host ? host.formatCount((stats.tokensIn || 0) + (stats.tokensOut || 0)) : "0"
      sub: host ? host.t("dash.tokensSub").arg(host.formatCount(stats.tokensIn)).arg(host.formatCount(stats.tokensOut)) : ""
      tint: 0.08
    }
    StatTile {
      width: parent.tileWidth
      icon: "\u{F09A8}"; label: host ? host.t("dash.words") : ""
      value: host ? host.formatCount(stats.words) : "0"
      tint: 0.08
    }
    StatTile {
      width: parent.tileWidth
      icon: "\u{F051B}"; label: host ? host.t("dash.aiTime") : ""
      value: host ? host.formatMs(stats.totalMs) : "0s"
      sub: host && stats.runs ? host.t("dash.aiTimeSub").arg(host.formatMs(stats.avgMs)) : ""
      tint: 0.14
    }
  }

  // ---- Activity chart.
  Column {
    width: parent.width
    spacing: Style.spacing.md
    readonly property var days: (stats.daily || []).slice(-14)
    readonly property real maxRuns: Math.max.apply(null, [1].concat(days.map(function(d) { return d.runs })))
    PanelSectionHeader { text: host ? host.t("dash.activity") : "" }
    Row {
      id: bars
      width: parent.width
      height: Style.space(56)
      spacing: Style.spacing.xs
      Repeater {
        model: parent.parent.days
        Item {
          required property var modelData
          width: (bars.width - bars.spacing * Math.max(0, bars.parent.days.length - 1)) / Math.max(1, bars.parent.days.length)
          height: bars.height
          Rectangle {
            anchors.bottom: parent.bottom
            width: parent.width
            height: Math.max(Style.spacing.hairline * 2, parent.height * modelData.runs / bars.parent.maxRuns)
            radius: Math.min(Style.cornerRadius, width / 3)
            color: modelData.runs > 0 ? Commons.Color.accent : Util.alpha(Commons.Color.foreground, 0.12)
            opacity: modelData.runs > 0 ? 0.85 : 1
          }
        }
      }
    }
  }

  // ---- Top templates.
  Column {
    width: parent.width
    spacing: Style.spacing.sm
    visible: (stats.top || []).length > 0
    PanelSectionHeader { text: host ? host.t("dash.top") : "" }
    Repeater {
      model: stats.top || []
      Item {
        required property var modelData
        width: page.width
        height: Style.space(20)
        PlainLabel { id: topLabel; text: modelData.label; width: parent.width * 0.38; anchors.verticalCenter: parent.verticalCenter }
        Rectangle {
          anchors.left: topLabel.right
          anchors.verticalCenter: parent.verticalCenter
          height: Style.space(6)
          radius: height / 2
          width: (parent.width * 0.5) * modelData.count / Math.max(1, (stats.top[0] || {}).count || 1)
          color: Commons.Color.accent
        }
        PlainLabel { anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter; text: Commons.I18n.formatNumber(modelData.count); opacity: 0.6 }
      }
    }
  }

  // ---- Recent history (click to copy the result).
  Column {
    width: parent.width
    spacing: Style.spacing.sm
    PanelSectionHeader { text: host ? host.t("dash.recent") : "" }
    PlainLabel {
      visible: (st.history || []).length === 0
      width: parent.width
      wrapMode: Text.Wrap
      opacity: 0.6
      text: host ? host.t("dash.noRecent") : ""
    }
    Repeater {
      model: st.history || []
      Rectangle {
        required property var modelData
        width: page.width
        height: histCol.implicitHeight + Style.spacing.lg * 2
        radius: Style.cornerRadius
        color: histMouse.containsMouse ? Util.alpha(Commons.Color.foreground, 0.08) : Util.alpha(Commons.Color.foreground, 0.04)
        Column {
          id: histCol
          anchors.left: parent.left
          anchors.right: parent.right
          anchors.verticalCenter: parent.verticalCenter
          anchors.margins: Style.spacing.lg
          spacing: Style.spacing.xxs
          Item {
            width: parent.width
            height: histLabel.implicitHeight
            PlainLabel { id: histLabel; text: modelData.label; font.bold: true; font.pixelSize: Style.font.bodySmall; color: Commons.Color.accent }
            PlainLabel {
              anchors.right: parent.right
              font.pixelSize: Style.font.caption
              opacity: 0.55
              text: host && host.copiedTs === String(modelData.ts) ? host.t("dash.copied")
                  : new Date(modelData.ts * 1000).toLocaleTimeString(Qt.locale(Commons.I18n.formatLocale), Locale.ShortFormat)
            }
          }
          PlainLabel {
            width: parent.width
            text: String(modelData.output || "").replace(/\s+/g, " ")
            maximumLineCount: 2
            wrapMode: Text.Wrap
          }
        }
        MouseArea {
          id: histMouse
          anchors.fill: parent
          hoverEnabled: true
          cursorShape: Qt.PointingHandCursor
          onClicked: host.copyText(modelData.output, modelData.ts)
        }
      }
    }
  }

  // ---- Typed triggers.
  Rectangle {
    width: parent.width
    height: autoCol.implicitHeight + Style.spacing.lg * 2
    radius: Style.cornerRadius
    color: Util.alpha(Commons.Color.foreground, 0.04)
    readonly property bool needsAccess: st.autoTrigger !== false && st.listener && st.listener.running === false
    Column {
      id: autoCol
      anchors.left: parent.left; anchors.right: parent.right
      anchors.verticalCenter: parent.verticalCenter
      anchors.margins: Style.spacing.lg
      spacing: Style.spacing.sm
      Item {
        width: parent.width
        height: autoToggle.implicitHeight
        PlainLabel { text: host ? host.t("dash.auto") : ""; anchors.verticalCenter: parent.verticalCenter; font.bold: true }
        ToggleSwitch {
          id: autoToggle
          anchors.right: parent.right
          anchors.verticalCenter: parent.verticalCenter
          checked: st.autoTrigger !== false
          onToggled: host.patchConfig({ autoTrigger: !(st.autoTrigger !== false) })
        }
      }
      PlainLabel {
        width: parent.width
        wrapMode: Text.Wrap
        font.pixelSize: Style.font.bodySmall
        color: parent.parent.needsAccess ? Commons.Color.urgent : Commons.Color.popups.text
        opacity: parent.parent.needsAccess ? 1 : 0.6
        text: !host ? "" : parent.parent.needsAccess ? host.t("dash.autoNeedsAccess") : host.t("dash.autoOff")
      }
    }
  }

  // ---- Footer.
  Item {
    width: parent.width
    height: tmplBtn.implicitHeight
    Button {
      id: tmplBtn
      anchors.left: parent.left
      iconText: "\u{F1A7C}"
      text: host ? host.t("dash.templates") : ""
      bordered: true
      onClicked: host.page = "templates"
    }
    Row {
      anchors.right: parent.right
      anchors.verticalCenter: parent.verticalCenter
      spacing: Style.spacing.md
      PlainLabel { text: host ? host.t("dash.preview") : ""; anchors.verticalCenter: parent.verticalCenter; opacity: 0.75; font.pixelSize: Style.font.bodySmall }
      ToggleSwitch {
        anchors.verticalCenter: parent.verticalCenter
        checked: st.preview === true
        onToggled: host.setPreview(!(st.preview === true))
      }
    }
  }
}
