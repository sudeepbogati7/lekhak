import QtQuick
import Quickshell
import qs.Commons
import qs.Commons as Commons

// Uses Omarchy's own agent marks where they exist, a monogram otherwise.
Rectangle {
  id: root
  property string providerId: ""
  property int size: Style.space(28)
  readonly property var assets: ({ "claude": "claude", "codex": "codex", "openrouter": "openrouter" })
  readonly property var letters: ({ "claude": "C", "codex": "X", "gemini-cli": "G", "gemini": "G", "groq": "g", "openai": "O", "openrouter": "R" })

  width: size
  height: size
  radius: Math.max(Style.cornerRadius, size * 0.22)
  color: Util.alpha(Commons.Color.foreground, 0.08)

  Image {
    id: img
    anchors.centerIn: parent
    width: root.size * 0.68
    height: width
    sourceSize.width: width * 2
    sourceSize.height: height * 2
    visible: status === Image.Ready
    source: root.assets[root.providerId]
      ? "file://" + Quickshell.env("OMARCHY_PATH") + "/shell/plugins/agents/assets/" + root.assets[root.providerId] + ".svg"
      : ""
  }
  PlainLabel {
    anchors.centerIn: parent
    visible: !img.visible
    text: root.letters[root.providerId] || "?"
    font.pixelSize: root.size * 0.5
    font.bold: true
    color: Commons.Color.accent
  }
}
