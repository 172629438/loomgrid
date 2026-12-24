import QtQuick
import QtQuick.Controls
import QtQuick.Controls.Basic as B

B.Popup {
    id: root

    required property Motion motion

    readonly property var tk: motion.tokens

    property bool live: false
    property bool ending: false

    property bool completedNormally: false

    signal finished()
    signal aborted()

    signal tapped(real px, real py)
    signal keyInput(int key)

    parent: Overlay.overlay

    x: 0
    y: 0

    width: parent ? parent.width : 0
    height: parent ? parent.height : 0

    padding: 0

    modal: true
    dim: false
    focus: true

    closePolicy: Popup.NoAutoClose

    background: null

    enter: Transition {}
    exit: Transition {}

    function launch() {
        if (live || ending)
            return false

        completedNormally = false
        live = true

        open()

        return true
    }

    function settle(success) {
        if (!live || ending)
            return

        ending = true
        completedNormally = success

        close()
    }

    function cancel() {
        settle(false)
    }

    onOpened: contentItem.forceActiveFocus()

    onClosed: {
        if (!live)
            return

        var ok = completedNormally

        live = false
        ending = false
        completedNormally = false

        if (ok)
            finished()
        else
            aborted()
    }

    contentItem: Item {
        focus: true

        Keys.priority: Keys.BeforeItem

        Keys.onPressed: function(event) {
            event.accepted = true

            if (!event.isAutoRepeat)
                root.keyInput(event.key)
        }

        MouseArea {
            anchors.fill: parent

            acceptedButtons: Qt.AllButtons

            onClicked: function(mouse) {
                root.tapped(mouse.x, mouse.y)
            }
        }
    }
}
