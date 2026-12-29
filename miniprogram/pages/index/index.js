// 首页（M3）：四步流程。设计：docs/05-小程序版开发指南.md §4 / 05b 前端设计说明
// 前端只依赖 docs/05 §2 的接口契约，核心引擎与后端字段均未改动。
const api = require('../../utils/api')
const fmt = require('../../utils/format')

const STEP_META = {
  1: { stepName: '选择文件', stepHint: '把要处理的文件加进来', stepPercent: 25 },
  2: { stepName: '设置水印', stepHint: '调好文字与样式再处理', stepPercent: 50 },
  3: { stepName: '正在处理', stepHint: '逐个上传，失败会自动跳过', stepPercent: 75 },
  4: { stepName: '处理完成', stepHint: '预览、转发或保存到手机', stepPercent: 100 },
}

function withStep(step, extra) {
  return Object.assign({ step: step }, STEP_META[step], extra || {})
}

const ERROR_TEXT = {
  unsupported: '不支持的文件格式，请更换文件后重试',
  too_large: '文件超过 10MB，请压缩后再试',
  encrypted: '文件已加密，无法添加水印',
  corrupt: '文件损坏或无法读取',
  not_found: '文件不存在或已被移走',
  no_font: '服务器缺少中文字体，请联系管理员',
  invalid_options: '水印参数不合法，请检查设置',
  rate_limit: '操作太频繁，请稍后再试',
  network: '网络连接失败，请检查网络后重试',
  download: '文件下载失败，请稍后重试',
  parse: '服务器返回异常，请稍后重试',
  http: '服务暂时不可用，请稍后重试',
}

function friendlyError(code, detail) {
  if (ERROR_TEXT[code]) return ERROR_TEXT[code]
  const raw = String(detail || code || '').trim()
  return raw ? (raw.length > 70 ? raw.slice(0, 70) + '…' : raw) : '处理失败，请稍后重试'
}

Page({
  data: {
    step: 1,
    stepName: STEP_META[1].stepName,
    stepHint: STEP_META[1].stepHint,
    stepPercent: 25,
    files: [],
    content: '内部资料 禁止外传',
    contentLen: 9,
    fontSize: 36,
    opacityPercent: 15,
    rotation: 45,
    rotationDisabled: false,
    colorIndex: 0,
    colorName: '灰',
    colors: [
      { value: '#808080', name: '灰' },
      { value: '#1B1D21', name: '黑' },
      { value: '#B3261E', name: '红' },
      { value: '#0A6C74', name: '青' },
    ],
    layouts: [
      { value: 'tile', label: '平铺' },
      { value: 'center', label: '居中' },
      { value: 'bottom', label: '底部' },
    ],
    layout: 'tile',
    nameTemplate: '{name}-水印{ext}',
    advancedOpen: false,
    wmMarks: [],
    processing: false,
    progress: 0,
    done: 0,
    total: 0,
    statusText: '就绪',
    results: [],
    hasResults: false,
    successCount: 0,
    failCount: 0,
    downloading: false,
  },

  onLoad() {
    this._syncPreview()
  },

  // 根据当前参数重算「效果预览」里的水印文字位置与样式。
  // 说明：这是效果示意，不是引擎渲染结果的像素级复刻。
  _syncPreview() {
    const d = this.data
    const content = String(d.content || '').trim() || '内部资料'
    const colorItem = d.colors[d.colorIndex] || d.colors[0]
    const color = colorItem.value
    const opacity = (d.opacityPercent / 100).toFixed(2)
    const deg = d.rotationDisabled ? 45 : d.rotation
    const px = Math.max(10, Math.min(22, Math.round(d.fontSize / 3)))
    let coords
    if (d.layout === 'center') {
      coords = [[50, 50]]
    } else if (d.layout === 'bottom') {
      coords = [[50, 84]]
    } else {
      coords = [
        [18, 24], [50, 24], [82, 24],
        [18, 50], [50, 50], [82, 50],
        [18, 76], [50, 76], [82, 76],
      ]
    }
    const marks = coords.map((c) => ({
      text: content,
      style:
        'left:' + c[0] + '%;top:' + c[1] + '%;font-size:' + px + 'px;color:' + color +
        ';opacity:' + opacity + ';transform:translate(-50%,-50%) rotate(-' + deg + 'deg);',
    }))
    this.setData({
      wmMarks: marks,
      contentLen: String(d.content || '').length,
      colorName: colorItem.name,
    })
  },

  // ── ① 选文件 ───────────────────────────────────────────
  onChooseFiles() {
    if (this.data.processing) return
    const globalData = (getApp() || {}).globalData || {}
    const maxCount = globalData.MAX_FILE_COUNT || 9
    const maxBytes = globalData.MAX_FILE_BYTES || 10 * 1024 * 1024
    const remain = maxCount - this.data.files.length
    if (remain <= 0) {
      wx.showToast({ title: '最多选择 ' + maxCount + ' 个文件', icon: 'none' })
      return
    }

    wx.chooseMessageFile({
      count: remain,
      type: 'file',
      extension: fmt.SUPPORTED_EXTS,
      success: (res) => {
        const seen = {}
        this.data.files.forEach((f) => { seen[f.name + ':' + f.size] = true })
        const added = []
        ;(res.tempFiles || []).forEach((f) => {
          const key = f.name + ':' + f.size
          if (seen[key]) return
          seen[key] = true
          const ext = fmt.extOf(f.name)
          added.push({
            id: key + ':' + added.length,
            name: f.name,
            path: f.path,
            size: f.size,
            sizeText: fmt.formatSize(f.size),
            ext: ext || 'file',
            tooLarge: f.size > maxBytes,
            isImage: fmt.isImage(ext),
            isSpreadsheet: fmt.isSpreadsheet(ext),
          })
        })
        if (!added.length) {
          wx.showToast({ title: '未新增文件（可能重复）', icon: 'none' })
          return
        }
        const files = this.data.files.concat(added)
        this.setData(withStep(2, {
          files: files,
          rotationDisabled: files.some((f) => f.isSpreadsheet),
        }))
        this._syncPreview()
        const skipped = added.filter((f) => f.tooLarge).length
        if (skipped) {
          wx.showToast({ title: skipped + ' 个文件超过 10MB', icon: 'none' })
        }
      },
      fail: (err) => {
        const msg = String((err && err.errMsg) || '')
        if (msg.indexOf('cancel') >= 0) return
        wx.showToast({ title: '选择文件失败', icon: 'none' })
      },
    })
  },

  onRemoveFile(e) {
    if (this.data.processing) return
    const index = Number(e.currentTarget.dataset.index)
    const files = this.data.files.slice()
    files.splice(index, 1)
    this.setData(withStep(files.length ? 2 : 1, {
      files: files,
      rotationDisabled: files.some((f) => f.isSpreadsheet),
    }))
    this._syncPreview()
  },

  // ── ② 水印设置 ─────────────────────────────────────────
  onContentInput(e) {
    this.setData({ content: e.detail.value })
    this._syncPreview()
  },
  onTemplateInput(e) { this.setData({ nameTemplate: e.detail.value }) },
  onOpacityChange(e) {
    this.setData({ opacityPercent: e.detail.value })
    this._syncPreview()
  },
  onFontSizeChange(e) {
    this.setData({ fontSize: e.detail.value })
    this._syncPreview()
  },
  onRotationChange(e) {
    this.setData({ rotation: e.detail.value })
    this._syncPreview()
  },
  onColorTap(e) {
    this.setData({ colorIndex: Number(e.currentTarget.dataset.index) })
    this._syncPreview()
  },
  onLayoutTap(e) {
    this.setData({ layout: e.currentTarget.dataset.value })
    this._syncPreview()
  },
  onToggleAdvanced() { this.setData({ advancedOpen: !this.data.advancedOpen }) },

  // ── ③ 处理 ────────────────────────────────────────────
  onStart() {
    if (this.data.processing) return
    const files = this.data.files
    if (!files.length) {
      wx.showToast({ title: '请先选择文件', icon: 'none' })
      return
    }
    if (!files.some((f) => !f.tooLarge)) {
      wx.showToast({ title: '文件均超过 10MB', icon: 'none' })
      return
    }

    const options = {
      content: this.data.content.trim() || '内部资料 禁止外传',
      font_size: Number(this.data.fontSize),
      color: this.data.colors[this.data.colorIndex].value,
      opacity: Number((this.data.opacityPercent / 100).toFixed(2)),
      rotation: this.data.rotationDisabled ? 0 : Number(this.data.rotation),
      layout: this.data.layout,
      name_template: this.data.nameTemplate.trim() || '{name}-水印{ext}',
    }

    this.setData(withStep(3, {
      processing: true,
      progress: 0,
      done: 0,
      total: files.length,
      results: [],
      hasResults: false,
      successCount: 0,
      failCount: 0,
      statusText: '正在上传第 1 个文件…',
    }))
    this._runBatch(files, options)
  },

  async _runBatch(files, options) {
    const results = []
    for (let i = 0; i < files.length; i++) {
      const f = files[i]
      if (f.tooLarge) {
        results.push(this._failResult(f, 'too_large'))
      } else {
        try {
          const data = await api.uploadWatermark(f.path, options)
          const entry = data && data.files && data.files[0]
          if (!entry) {
            const err = new Error('服务器未返回结果')
            err.code = 'parse'
            throw err
          }
          const outName = entry.name || f.name
          const ext = fmt.extOf(outName)
          results.push({
            id: f.id,
            name: outName,
            success: !!entry.success,
            errorText: entry.success ? '' : friendlyError(entry.error),
            url: entry.url || '',
            ext: ext,
            isImage: fmt.isImage(ext),
            canDocument: fmt.isDocument(ext),
          })
        } catch (err) {
          results.push(this._failResult(f, err.code, err.message))
        }
      }
      const done = i + 1
      this.setData({
        done: done,
        progress: Math.round((done / files.length) * 100),
        statusText: '已完成 ' + done + ' / ' + files.length,
        results: results.slice(),
      })
    }

    const successCount = results.filter((r) => r.success).length
    this.setData(withStep(4, {
      processing: false,
      results: results,
      hasResults: true,
      successCount: successCount,
      failCount: results.length - successCount,
      statusText: '完成：成功 ' + successCount + ' · 失败 ' + (results.length - successCount),
    }))
    wx.showToast({
      title: successCount ? '处理完成' : '全部失败，请检查原因',
      icon: successCount ? 'success' : 'none',
    })
  },

  _failResult(file, code, detail) {
    return {
      id: file.id,
      name: file.name,
      success: false,
      errorText: friendlyError(code, detail),
      url: '',
      ext: file.ext,
      isImage: file.isImage,
      canDocument: false,
    }
  },

  // ── ④ 结果：预览 / 转发 / 保存 ────────────────────────
  async onResultAction(e) {
    if (this.data.downloading) return
    const index = Number(e.currentTarget.dataset.index)
    const action = e.currentTarget.dataset.action
    const item = this.data.results[index]
    if (!item || !item.url) {
      wx.showToast({ title: '该文件没有可用结果', icon: 'none' })
      return
    }

    this.setData({ downloading: true })
    wx.showLoading({ title: '准备文件…' })
    try {
      const filePath = await api.downloadFile(item.url)
      wx.hideLoading()
      if (action === 'preview') {
        if (item.isImage) {
          wx.previewImage({ urls: [filePath] })
        } else if (item.canDocument) {
          wx.openDocument({ filePath: filePath, fileType: '.' + item.ext, showMenu: true })
        } else {
          wx.showToast({ title: '该格式暂不支持预览，请转发查看', icon: 'none' })
        }
      } else if (action === 'share' || action === 'save') {
        if (!wx.shareFileMessage) {
          wx.showToast({ title: '当前微信版本不支持转发文件', icon: 'none' })
          return
        }
        if (action === 'save' && item.isImage) {
          wx.saveImageToPhotosAlbum({
            filePath: filePath,
            success: () => wx.showToast({ title: '已保存到相册', icon: 'success' }),
            fail: () => wx.showToast({ title: '请允许访问相册后重试', icon: 'none' }),
          })
          return
        }
        await wx.shareFileMessage({ filePath: filePath, fileName: item.name })
        if (action === 'save') {
          wx.showToast({ title: '请在聊天中长按保存', icon: 'none' })
        }
      }
    } catch (err) {
      wx.hideLoading()
      const msg = String((err && err.errMsg) || '')
      if (msg.indexOf('cancel') >= 0) return
      wx.showToast({ title: friendlyError(err && err.code, msg || '操作失败'), icon: 'none' })
    } finally {
      this.setData({ downloading: false })
    }
  },

  onReset() {
    if (this.data.processing) return
    this.setData(withStep(1, {
      files: [],
      results: [],
      hasResults: false,
      successCount: 0,
      failCount: 0,
      progress: 0,
      done: 0,
      total: 0,
      statusText: '就绪',
    }))
    this._syncPreview()
  },
})
