#include "playerinput.h"
#include <QCoreApplication>
#include <QKeyEvent>
#include <QKeySequence>
#include <QMouseEvent>

int PlayerInput::keyForName(const QString &name) {
    const auto sequence = QKeySequence::fromString(name, QKeySequence::PortableText);
    if (sequence.count() != 1 || sequence[0].keyboardModifiers() != Qt::NoModifier) return Qt::Key_unknown;
    const int key = sequence[0].key();
    if (key == Qt::Key_unknown || key == Qt::Key_Escape || key == Qt::Key_Control || key == Qt::Key_Shift
        || key == Qt::Key_Alt || key == Qt::Key_Meta || key == Qt::Key_AltGr) return Qt::Key_unknown;
    return key;
}
QString PlayerInput::nameForKey(int key) {
    const auto name = QKeySequence(QKeyCombination(Qt::NoModifier, Qt::Key(key))).toString(QKeySequence::PortableText);
    return keyForName(name) == key ? name : QString();
}
PlayerInput::PlayerInput(const QString &key, bool supported, bool enabled, QObject *parent, int graceMs)
    : QObject(parent), m_keyName(key), m_key(keyForName(key)), m_graceMs(graceMs), m_supported(supported) {
    m_timer.start();
    if (enabled) qApp->installEventFilter(this);
}
void PlayerInput::setActiveFromSession(bool active) {
    if (!m_supported || m_active == active) return;
    m_active = active; m_havePosition = false; emit activeChanged();
}
bool PlayerInput::eventFilter(QObject *, QEvent *event) {
    if (event->type() == QEvent::KeyPress || event->type() == QEvent::KeyRelease) {
        auto key = static_cast<QKeyEvent *>(event);
        if (m_supported && key->key() == m_key) {
            if (event->type() == QEvent::KeyPress && !key->isAutoRepeat() && !m_keyDown) {
                m_keyDown = true; setActiveFromSession(!m_active); emit activationRequested(m_active);
            } else if (event->type() == QEvent::KeyRelease && !key->isAutoRepeat()) m_keyDown = false;
            return true;
        }
        if (event->type() == QEvent::KeyPress && key->key() == Qt::Key_Escape) {
            emit dismissRequested(); return true;
        }
        if (m_active) return false;
        if (event->type() == QEvent::KeyPress) {
            if (m_timer.elapsed() >= m_graceMs) emit dismissRequested();
            return true;
        }
    }
    if (m_active || m_timer.elapsed() < m_graceMs) return false;
    if (event->type() == QEvent::MouseMove) {
        const auto position = static_cast<QMouseEvent *>(event)->globalPosition();
        if (!m_havePosition) { m_position = position; m_havePosition = true; }
        else if ((position - m_position).manhattanLength() > 8) { emit dismissRequested(); return true; }
    } else if (event->type() == QEvent::MouseButtonPress || event->type() == QEvent::Wheel || event->type() == QEvent::TouchBegin) {
        emit dismissRequested(); return true;
    }
    return false;
}
