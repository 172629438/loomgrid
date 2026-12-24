import QtQuick

QtObject {
    id: root

    required property var tokens

    // 总开关：减少动态效果
    property bool reduceMotion: false

    // 与 Ultra 的 _global_enable_particles 对应
    property bool particles: true

    readonly property bool animated: !reduceMotion
    readonly property bool allowParticles: animated && particles

    readonly property int d1: Math.max(1, Math.round(tokens.dur1))
    readonly property int d2: Math.max(1, Math.round(tokens.dur2))
    readonly property int d3: Math.max(1, Math.round(tokens.dur3))
    readonly property int d4: Math.max(1, Math.round(tokens.dur4))

    readonly property int particleLimit: 70
    readonly property int toastLimit: 3

    // 整个应用只允许一个导览。
    // QObject 被销毁后引用自动归零。
    property QtObject tourOwner: null

    function ms(normalDuration) {
        return animated ? Math.max(0, Math.round(normalDuration)) : 0
    }

    function clamp(value, lo, hi) {
        return Math.max(lo, Math.min(hi, value))
    }
}
