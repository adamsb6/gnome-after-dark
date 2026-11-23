#include "content.h"
#include <QDir>
#include <QFile>
#include <QFileInfo>
#include <QMimeDatabase>
#include <QWebEngineUrlRequestJob>
#include <QWebEngineUrlScheme>

Content::Content(const QString &root, QObject *parent) : QWebEngineUrlSchemeHandler(parent), m_root(root) {}

void Content::registerScheme() {
    QWebEngineUrlScheme scheme("afterdark");
    scheme.setSyntax(QWebEngineUrlScheme::Syntax::Host);
    scheme.setFlags(QWebEngineUrlScheme::SecureScheme | QWebEngineUrlScheme::CorsEnabled
                    | QWebEngineUrlScheme::FetchApiAllowed);
    QWebEngineUrlScheme::registerScheme(scheme);
}

QString Content::resolvePath(const QString &root, const QString &path) {
    const QString base = QFileInfo(root).canonicalFilePath();
    const QString file = QFileInfo(QDir(root).filePath(path.mid(path.startsWith('/') ? 1 : 0))).canonicalFilePath();
    if (base.isEmpty() || file.isEmpty() || !file.startsWith(base + '/') || !QFileInfo(file).isFile()) return {};
    const QString relative = QDir(base).relativeFilePath(file);
    if (!relative.startsWith("all/") && !relative.startsWith("img/") && !relative.startsWith("fonts/")) return {};
    return file;
}

void Content::requestStarted(QWebEngineUrlRequestJob *job) {
    if (job->requestMethod() != "GET" || job->requestUrl().host() != "bundle") {
        job->fail(QWebEngineUrlRequestJob::RequestDenied); return;
    }
    const QString path = resolvePath(m_root, job->requestUrl().path());
    if (path.isEmpty()) { job->fail(QWebEngineUrlRequestJob::UrlNotFound); return; }
    auto file = new QFile(path, job);
    if (!file->open(QIODevice::ReadOnly)) { job->fail(QWebEngineUrlRequestJob::RequestFailed); return; }
    QByteArray mime = QMimeDatabase().mimeTypeForFile(path).name().toUtf8();
    if (path.endsWith(".js")) mime = "text/javascript";
    job->reply(mime, file);
}
