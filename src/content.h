#pragma once
#include <QWebEngineUrlSchemeHandler>

class Content : public QWebEngineUrlSchemeHandler {
public:
    explicit Content(const QString &root, QObject *parent = nullptr);
    void requestStarted(QWebEngineUrlRequestJob *job) override;
    static void registerScheme();
    static QString resolvePath(const QString &root, const QString &path);
    static QString resolveAudioPath(const QString &directory, const QString &name);
    static QByteArray receiveDesktop(const QString &socketPath, const QString &token, QString &error);
    void setDesktopFrame(const QByteArray &png) { m_frame = png; }
    void setAudioDirectory(const QString &directory) { m_audioDirectory = directory; }
private:
    QString m_root;
    QString m_audioDirectory;
    QByteArray m_frame;
};
