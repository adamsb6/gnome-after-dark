#include "content.h"
#include <QDir>
#include <QFile>
#include <QFileInfo>
#include <QMimeDatabase>
#include <QWebEngineUrlRequestJob>
#include <QWebEngineUrlScheme>
#include <QBuffer>
#include <QLocalSocket>
#include <QImage>
#include <QtEndian>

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

QString Content::resolveAudioPath(const QString &directory, const QString &name) {
    const auto base = QFileInfo(directory).canonicalFilePath();
    const auto path = QFileInfo(QDir(directory).filePath(name)).canonicalFilePath();
    if (base.isEmpty() || name.isEmpty() || name.contains('/') || name.contains('\\')
        || !name.endsWith(".wav", Qt::CaseInsensitive) || !path.startsWith(base + '/')
        || !QFileInfo(path).isFile() || QFileInfo(path).size() > 64*1024*1024) return {};
    return path;
}

void Content::requestStarted(QWebEngineUrlRequestJob *job) {
    if (job->requestMethod() != "GET" || job->requestUrl().host() != "bundle") {
        job->fail(QWebEngineUrlRequestJob::RequestDenied); return;
    }
    if (job->requestUrl().path() == "/runtime/desktop.png" && !m_frame.isEmpty()) {
        auto frame = new QBuffer(job); frame->setData(m_frame); frame->open(QIODevice::ReadOnly);
        job->reply("image/png", frame); return;
    }
    if (job->requestUrl().path().startsWith("/user-audio/")) {
        const auto name = job->requestUrl().path().mid(12);
        const auto path = resolveAudioPath(m_audioDirectory, name);
        if (path.isEmpty()) {
            job->fail(QWebEngineUrlRequestJob::RequestDenied); return;
        }
        auto file = new QFile(path,job);
        if (!file->open(QIODevice::ReadOnly)) { job->fail(QWebEngineUrlRequestJob::RequestFailed); return; }
        job->reply("audio/wav",file); return;
    }
    const QString path = resolvePath(m_root, job->requestUrl().path());
    if (path.isEmpty()) { job->fail(QWebEngineUrlRequestJob::UrlNotFound); return; }
    auto file = new QFile(path, job);
    if (!file->open(QIODevice::ReadOnly)) { job->fail(QWebEngineUrlRequestJob::RequestFailed); return; }
    QByteArray mime = QMimeDatabase().mimeTypeForFile(path).name().toUtf8();
    if (path.endsWith(".js")) mime = "text/javascript";
    job->reply(mime, file);
}

QByteArray Content::receiveDesktop(const QString &socketPath, const QString &token, QString &error) {
    QLocalSocket socket; socket.connectToServer(socketPath);
    if (!socket.waitForConnected(3000)) { error = "Cannot connect to desktop capture."; return {}; }
    socket.write(token.toUtf8() + '\n'); socket.flush();
    QByteArray bytes;
    auto readBytes = [&](qint64 count) {
        while (bytes.size() < count) {
            bytes += socket.read(count - bytes.size());
            if (bytes.size() < count && !socket.waitForReadyRead(5000)) return false;
        }
        return true;
    };
    if (!readBytes(4)) { error = "Incomplete desktop capture response."; return {}; }
    const auto size = qFromBigEndian<quint32>(reinterpret_cast<const uchar *>(bytes.constData())); bytes.clear();
    if (!size || size > 64 * 1024 * 1024 || !readBytes(size)) { error = "Invalid desktop capture frame."; return {}; }
    const auto image = QImage::fromData(bytes, "PNG");
    if (image.isNull()) { error = "Cannot decode the captured desktop."; return {}; }
    return bytes;
}
