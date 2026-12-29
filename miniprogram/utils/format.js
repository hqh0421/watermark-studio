// 文件类型与大小展示。与核心引擎 watermark_studio/formats/__init__.py 的注册表保持一致。

const SUPPORTED_EXTS = [
  'pdf', 'docx', 'xlsx', 'pptx', 'doc', 'xls', 'ppt',
  'dotx', 'xltx', 'potx', 'jpg', 'jpeg', 'png', 'bmp',
  'webp', 'tiff', 'tif', 'heic', 'heif', 'gif', 'html', 'htm',
]

const IMAGE_EXTS = ['jpg', 'jpeg', 'png', 'bmp', 'webp', 'tiff', 'tif', 'heic', 'heif', 'gif']
const DOCUMENT_EXTS = ['pdf', 'doc', 'docx', 'xls', 'xlsx', 'ppt', 'pptx']
const SPREADSHEET_EXTS = ['xlsx', 'xltx', 'xls']

function extOf(name) {
  const dot = String(name || '').lastIndexOf('.')
  return dot < 0 ? '' : String(name).slice(dot + 1).toLowerCase()
}

function formatSize(bytes) {
  const n = Number(bytes) || 0
  if (n < 1024) return n + ' B'
  if (n < 1024 * 1024) return (n / 1024).toFixed(1) + ' KB'
  return (n / 1024 / 1024).toFixed(1) + ' MB'
}

function isImage(ext) {
  return IMAGE_EXTS.indexOf(String(ext).toLowerCase()) >= 0
}

function isDocument(ext) {
  return DOCUMENT_EXTS.indexOf(String(ext).toLowerCase()) >= 0
}

function isSpreadsheet(ext) {
  return SPREADSHEET_EXTS.indexOf(String(ext).toLowerCase()) >= 0
}

module.exports = {
  SUPPORTED_EXTS,
  extOf,
  formatSize,
  isImage,
  isDocument,
  isSpreadsheet,
}
