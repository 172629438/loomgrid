import QtQuick

// 弹层退场：更快、更小幅度；退场不抢戏。
Transition {
    ParallelAnimation {
        NumberAnimation {
            property: "opacity"
            from: 1
            to: 0
            duration: theme.motionOn ? (theme.motionExit || theme.dur1) : 0
            easing.type: Easing.InCubic
        }
        NumberAnimation {
            property: "scale"
            from: 1
            to: 0.993
            duration: theme.motionOn ? (theme.motionExit || theme.dur1) : 0
            easing.type: Easing.InCubic
        }
    }
}
