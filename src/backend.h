#pragma once
#include <QObject>
#include <QJsonObject>
#include <QUrl>
#include <QVariantList>

class Backend : public QObject {
    Q_OBJECT
    Q_PROPERTY(QVariantList modules READ modules CONSTANT)
    Q_PROPERTY(QVariantList fields READ fields NOTIFY changed)
    Q_PROPERTY(QString selected READ selected WRITE select NOTIFY changed)
    Q_PROPERTY(QString moduleName READ moduleName NOTIFY changed)
    Q_PROPERTY(QString edition READ edition NOTIFY changed)
    Q_PROPERTY(QUrl previewUrl READ previewUrl NOTIFY changed)
    Q_PROPERTY(bool dirty READ dirty NOTIFY changed)
    Q_PROPERTY(QString error READ error NOTIFY changed)
    Q_PROPERTY(bool shuffle READ shuffle WRITE setShuffle NOTIFY changed)
    Q_PROPERTY(bool allMonitors READ allMonitors WRITE setAllMonitors NOTIFY changed)
    Q_PROPERTY(QString hostScript READ hostScript NOTIFY changed)
    Q_PROPERTY(QString notice READ notice NOTIFY changed)
    Q_PROPERTY(bool integrationBusy READ integrationBusy NOTIFY changed)
public:
    Backend(const QString &root, const QString &configPath = {}, QObject *parent = nullptr);
    QVariantList modules() const;
    QVariantList fields() const;
    QString selected() const;
    QString moduleName() const;
    QString edition() const;
    QUrl previewUrl() const;
    bool dirty() const { return m_draft != m_saved; }
    QString error() const { return m_error; }
    bool shuffle() const;
    bool allMonitors() const;
    QString hostScript() const;
    QString notice() const { return m_notice; }
    bool integrationBusy() const { return m_integrationBusy; }
    QJsonObject config() const { return m_draft; }
    bool valid() const { return !m_catalog.isEmpty() && m_error.isEmpty(); }
    bool validate(const QJsonObject &config, QString &error) const;
    bool replaceConfig(const QJsonObject &config);
    void setAudioOwner(bool value) { m_audioOwner = value; }
    void select(const QString &id);
    void setShuffle(bool value);
    void setAllMonitors(bool value);
    Q_INVOKABLE QString value(const QString &name) const;
    Q_INVOKABLE void setValue(const QString &name, const QString &value);
    Q_INVOKABLE void resetModule();
    Q_INVOKABLE void revert();
    Q_INVOKABLE bool save();
    Q_INVOKABLE void preview();
    Q_INVOKABLE void integration(const QString &action);
    Q_INVOKABLE void randomModule();
    Q_INVOKABLE void screenshot(const QString &path);
signals:
    void changed();
private:
    QJsonObject module() const;
    QJsonObject defaults() const;
    QString m_root, m_configPath, m_error;
    QList<QJsonObject> m_catalog;
    QJsonObject m_saved, m_draft;
    bool m_audioOwner = false;
    bool m_loadFailed = false;
    bool m_integrationBusy = false;
    QString m_notice;
};
