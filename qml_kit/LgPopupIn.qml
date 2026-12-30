import QtQuick

// 弹层进场：只做 1.5% 缩放 + 淡入，不做弹跳式放大。
Transition {
    ParallelAnimation {
        NumberAnimation {
            property: "opacity"
            from: 0
            to: 1
            duration: theme.motionOn ? (theme.motionState || theme.dur2) : 0
            easing.type: Easing.OutCubic
        }
        NumberAnimation {
            property: "scale"
            from: 0.985
            to: 1
            duration: theme.motionOn ? (theme.motionEnter || theme.dur3) : 0
            easing.type: Easing.OutCubic
        }
    }
}
