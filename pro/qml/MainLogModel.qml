import QtQuick

ListModel {
    id: root

    property int maximumBlockCount: 2000

    signal appended()

    function appendMessage(message) {
        const timestamp = Qt.formatTime(
            new Date(),
            "HH:mm:ss"
        )

        appendTimestampedMessage(
            "[" + timestamp + "] " + String(message)
        )
    }

    function appendTimestampedMessage(message) {
        const lines = String(message)
            .replace(/\r\n/g, "\n")
            .replace(/\r/g, "\n")
            .split("\n")

        for (let index = 0; index < lines.length; ++index) {
            append({
                line: lines[index]
            })
        }

        const excess = count - maximumBlockCount

        if (excess > 0)
            remove(0, excess)

        appended()
    }
}
