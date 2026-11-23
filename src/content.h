#pragma once
#include <QWebEngineUrlSchemeHandler>

class Content : public QWebEngineUrlSchemeHandler {
public:
    explicit Content(const QString &root, QObject *parent = nullptr);
    void requestStarted(QWebEngineUrlRequestJob *job) override;
    static void registerScheme();
    static QString resolvePath(const QString &root, const QString &path);
    static QByteArray receiveDesktop(const QString &socketPath, const QString &token, QString &error);
    void setDesktopFrame(const QByteArray &png) { m_frame = png; }
private:
    QString m_root;
    QByteArray m_frame;
};
