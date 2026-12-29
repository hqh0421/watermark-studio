// HTTP 层：严格复用 docs/05-小程序版开发指南.md §2 的接口契约，不改后端字段。

const globalData = (getApp() || {}).globalData || {}
const BASE_URL = (globalData.BASE_URL || 'https://your-domain.example.com').replace(/\/$/, '')

function describeHttpError(res, data) {
  const err = new Error((data && (data.detail || data.message)) || '请求失败（' + res.statusCode + '）')
  if (res.statusCode === 413) err.code = 'too_large'
  else if (res.statusCode === 429) err.code = 'rate_limit'
  else if (res.statusCode === 422) err.code = 'invalid_options'
  else err.code = 'http'
  err.status = res.statusCode
  return err
}

function parseResponse(res) {
  let data = res.data
  if (typeof data === 'string') {
    try {
      data = JSON.parse(data)
    } catch (e) {
      const err = new Error('服务器返回的数据无法解析')
      err.code = 'parse'
      throw err
    }
  }
  if (res.statusCode >= 400) throw describeHttpError(res, data)
  return data
}

function uploadWatermark(filePath, options) {
  return new Promise(function (resolve, reject) {
    wx.uploadFile({
      url: BASE_URL + '/api/watermark',
      filePath: filePath,
      name: 'files',
      formData: { options: JSON.stringify(options) },
      timeout: 120000,
      success: function (res) {
        try {
          resolve(parseResponse(res))
        } catch (err) {
          reject(err)
        }
      },
      fail: function (err) {
        const e = new Error(err.errMsg || '网络请求失败')
        e.code = 'network'
        reject(e)
      },
    })
  })
}

function downloadFile(url) {
  const fullUrl = String(url || '').indexOf('http') === 0 ? url : BASE_URL + url
  return new Promise(function (resolve, reject) {
    wx.downloadFile({
      url: fullUrl,
      timeout: 120000,
      success: function (res) {
        if (res.statusCode >= 400) {
          const e = new Error('下载失败（' + res.statusCode + '）')
          e.code = 'download'
          reject(e)
          return
        }
        resolve(res.tempFilePath)
      },
      fail: function (err) {
        const e = new Error(err.errMsg || '下载失败')
        e.code = 'network'
        reject(e)
      },
    })
  })
}

module.exports = {
  BASE_URL,
  uploadWatermark,
  downloadFile,
}
