import QtQuick
import Quickshell.Io

// One `lekhak` CLI call at a time; later calls queue. Output is one JSON object.
Item {
  id: root
  property string exe: ""
  property var queue: []
  property var current: null
  readonly property bool busy: proc.running || queue.length > 0

  // call(["status"], function(json, exitCode) {...}, optionalStdin)
  function call(args, cb, input) {
    var q = root.queue.slice()
    q.push({ args: args, cb: cb || null, input: input === undefined ? null : String(input) })
    root.queue = q
    if (!proc.running) next()
  }

  function next() {
    if (root.queue.length === 0 || proc.running || !root.exe) return
    var q = root.queue.slice()
    root.current = q.shift()
    root.queue = q
    proc.command = [root.exe].concat(root.current.args)
    proc.stdinEnabled = root.current.input !== null
    proc.running = true
  }

  Process {
    id: proc
    running: false
    onStarted: {
      if (stdinEnabled && root.current && root.current.input !== null) {
        write(root.current.input)
        stdinEnabled = false
      }
    }
    stdout: StdioCollector {
      id: out
      waitForEnd: true
    }
    onExited: function(exitCode) {
      var job = root.current
      root.current = null
      var data = null
      try { data = JSON.parse(out.text) } catch (e) { data = { ok: false, error: "Lekhak returned no data" } }
      if (job && job.cb) job.cb(data, exitCode)
      Qt.callLater(root.next)
    }
  }
}
