#pragma once
#include <QObject>
#include <QElapsedTimer>
#include <QPointF>

class PlayerInput : public QObject {
    Q_OBJECT
    Q_PROPERTY(bool active READ active NOTIFY activeChanged)
    Q_PROPERTY(bool supported READ supported CONSTANT)
    Q_PROPERTY(QString keyName READ keyName CONSTANT)
public:
    PlayerInput(const QString &key, bool supported, bool enabled, QObject *parent = nullptr, int graceMs = 600);
    static int keyForName(const QString &name);
    static QString nameForKey(int key);
    bool active() const { return m_active; }
    bool supported() const { return m_supported; }
    QString keyName() const { return m_keyName; }
    void setActiveFromSession(bool active);
signals:
    void activeChanged();
    void activationRequested(bool active);
    void dismissRequested();
protected:
    bool eventFilter(QObject *, QEvent *event) override;
private:
    QElapsedTimer m_timer;
    QPointF m_position;
    QString m_keyName;
    int m_key, m_graceMs;
    bool m_supported, m_active = false, m_keyDown = false, m_havePosition = false;
};
