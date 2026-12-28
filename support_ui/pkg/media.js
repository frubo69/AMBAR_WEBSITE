// Только локальная подготовка. Обрабатывать очередь снимков последовательно.
// Сервер принимает JPEG до 5 МБ. Остальные пороги заданы для прототипа.
async function prepareSupportPhoto(file) {
  const sourceLimit = 25000000, pixelLimit = 52000000, side = 1920, outputLimit = 3600000
  const fail = reason => { throw new Error(reason) }
  if (!file || typeof file.slice !== 'function') fail('format')
  if (!Number.isSafeInteger(file.size) || file.size < 1 || file.size > sourceLimit) fail('size')
  const mime = String(file.type || '').toLowerCase().split(';')[0].trim()
  if (mime && mime !== 'application/octet-stream' &&
      !/^image\/(jpeg|jpg|pjpeg|png|x-png|gif|webp|heic|heif|avif)$/.test(mime)) fail('format')

  function read(blob, method) {
    return new Promise((resolve, reject) => {
      const reader = new FileReader()
      reader.onload = () => resolve(reader.result)
      reader.onerror = reader.onabort = () => reject(new Error('decode'))
      reader[method](blob)
    })
  }
  function check(w, h) {
    if (!(w > 0 && h > 0)) fail('decode')
    if (w * h > pixelLimit) fail('size')
  }

  // Проверяем байты, включая случаи, когда расширение или MIME не соответствуют содержимому.
  function inspect(buffer) {
    const b = new Uint8Array(buffer), v = new DataView(buffer)
    const ascii = (at, count) => String.fromCharCode(...b.subarray(at, at + count))
    if (b[0] === 255 && b[1] === 216 && b[2] === 255) {
      // Ранний отсев очень больших JPEG. Окончательная проверка после декодирования.
      let p = 2
      while (p + 8 < b.length && b[p] === 255) {
        while (b[p] === 255) p++
        const marker = b[p++]
        if (marker === 218 || marker === 217 || p + 7 > b.length) break
        if (marker >= 192 && marker <= 207 && ![196,200,204].includes(marker)) {
          check(v.getUint16(p + 5), v.getUint16(p + 3))
          break
        }
        const n = v.getUint16(p)
        if (n < 2) break
        p += n
      }
      return 'jpeg'
    }
    if (b[0] === 137 && ascii(1,3) === 'PNG' && b[4] === 13 && b[5] === 10 && b[6] === 26 && b[7] === 10) {
      if (b.length >= 24) check(v.getUint32(16), v.getUint32(20))
      return 'png'
    }
    if (/^GIF8[79]a$/.test(ascii(0,6))) {
      if (b.length >= 10) check(v.getUint16(6,true), v.getUint16(8,true))
      return 'gif'
    }
    if (ascii(0,4) === 'RIFF' && ascii(8,4) === 'WEBP') {
      if (ascii(12,4) === 'VP8X' && b.length >= 30) {
        const u24 = i => b[i] + b[i+1] * 256 + b[i+2] * 65536
        check(u24(24)+1, u24(27)+1)
      }
      return 'webp'
    }
    if (ascii(4,4) === 'ftyp') {
      const brands = [ascii(8,4)]
      for (let i = 16; i + 4 <= Math.min(b.length,128,v.getUint32(0)); i += 4) brands.push(ascii(i,4))
      if (brands.includes('avif')) return 'avif'
      if (brands.some(x => ['heic','heix','hevc','hevx'].includes(x))) return 'heic'
      if (brands.includes('mif1')) return 'heif'
    }
    fail('format')
  }

  let bitmap, image, url, canvas
  try {
    const header = file.slice(0,262144)
    const format = inspect(header.arrayBuffer ? await header.arrayBuffer() : await read(header,'readAsArrayBuffer'))
    const source = file.slice(0, file.size, 'image/' + format)
    // Правильный поворот применяет декодер. Не поворачивать повторно по EXIF.
    if (typeof createImageBitmap === 'function') {
      try { bitmap = await createImageBitmap(source,{imageOrientation:'from-image'}) }
      catch { /* WebKit может декодировать этот же формат через Image. */ }
    }
    if (!bitmap) {
      image = new Image()
      image.decoding = 'async'
      url = URL.createObjectURL(source)
      await new Promise((resolve, reject) => {
        image.onload = resolve
        image.onerror = () => reject(new Error('decode'))
        image.src = url
      })
    }
    const w = bitmap ? bitmap.width : image.naturalWidth
    const h = bitmap ? bitmap.height : image.naturalHeight
    check(w,h)
    canvas = document.createElement('canvas')
    const ctx = canvas.getContext('2d',{alpha:false})
    if (!ctx) fail('decode')
    let rendered = false
    for (const [edge,quality] of [[side,0.88],[side,0.76],[1440,0.74],[1024,0.68]]) {
      const scale = Math.min(1,edge / Math.max(w,h))
      const width = Math.max(1,Math.round(w*scale)), height = Math.max(1,Math.round(h*scale))
      if (!rendered || canvas.width !== width || canvas.height !== height) {
        canvas.width = width
        canvas.height = height
        ctx.imageSmoothingEnabled = true
        ctx.imageSmoothingQuality = 'high'
        ctx.fillStyle = '#fff'
        ctx.fillRect(0,0,width,height)
        ctx.drawImage(bitmap || image,0,0,width,height)
        rendered = true
      }
      let src
      if (typeof canvas.toBlob === 'function') {
        const blob = await new Promise(resolve => canvas.toBlob(resolve,'image/jpeg',quality))
        if (!blob || blob.type !== 'image/jpeg' || !blob.size) fail('decode')
        if (blob.size > outputLimit) continue
        src = await read(blob,'readAsDataURL')
      } else {
        src = canvas.toDataURL('image/jpeg',quality)
      }
      const prefix = 'data:image/jpeg;base64,'
      if (typeof src !== 'string' || !src.startsWith(prefix) || src.length === prefix.length) fail('decode')
      if (src.length - prefix.length > Math.ceil(outputLimit / 3) * 4) continue
      // Перекодирование удаляет EXIF. Исходное имя не передаём в чат.
      return {src,width,height,name:'photo.jpg'}
    }
    fail('size')
  } catch (e) {
    if (e?.message === 'size' || e?.message === 'format') throw e
    throw new Error('decode')
  } finally {
    if (typeof bitmap?.close === 'function') bitmap.close()
    if (image) {
      image.onload = image.onerror = null
      image.removeAttribute('src')
    }
    if (url) URL.revokeObjectURL(url)
    if (canvas) { canvas.width = 0; canvas.height = 0 }
  }
}
