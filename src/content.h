#pragma once
#include <QWebEngineUrlSchemeHandler>

class Content : public QWebEngineUrlSchemeHandler {
public:
    explicit Content(const QString &root, QObject *parent = nullptr);
    void requestStarted(QWebEngineUrlRequestJob *job) override;
    static void registerScheme();
    static QString resolvePath(const QString &root, const QString &path);
private:
    QString m_root;
};
