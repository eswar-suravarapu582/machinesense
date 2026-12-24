"""Every sentence the demo and the incident report show, in English and Japanese."""

MACHINES = {
    "pump": {"en": "Pump", "ja": "ポンプ"},
    "valve": {"en": "Valve", "ja": "バルブ"},
    "slider": {"en": "Slide rail", "ja": "スライドレール"},
    "fan": {"en": "Industrial fan", "ja": "産業用ファン"},
}

# The faults recorded for each machine type, from Table 2 of the MIMII paper (arXiv 1909.09347)
CHECKS = {
    "pump": {"en": ["Leaks", "Contamination", "Clogging"], "ja": ["漏れ", "異物の混入", "詰まり"]},
    "valve": {"en": ["Contamination"], "ja": ["異物の混入"]},
    "slider": {
        "en": ["Rail damage", "Loose belt", "Missing grease"],
        "ja": ["レールの損傷", "ベルトのゆるみ", "グリース切れ"],
    },
    "fan": {
        "en": ["Unbalanced blades", "Voltage changes", "Clogging"],
        "ja": ["羽根のアンバランス", "電圧の変化", "詰まり"],
    },
}

TEXT = {
    "title": {"en": "Does this machine sound healthy?", "ja": "この機械の音は正常ですか？"},
    "intro": {
        "en": "MachineSense has learned the normal sound of 16 factory machines. Pick one and play it a recording. "
        "It tells you whether the sound is unusual and what to check first.",
        "ja": "MachineSenseは、工場で使われる機械16台の正常な音を学習しています。機械と録音を選ぶと、"
        "異音かどうかを判定し、最初に点検する箇所を表示します。",
    },
    "type": {"en": "Machine type", "ja": "機械の種類"},
    "number": {"en": "Machine number", "ja": "号機"},
    "sound": {"en": "Recording", "ja": "録音"},
    "normal": {"en": "Normal sample", "ja": "正常音のサンプル"},
    "anomaly": {"en": "Faulty sample", "ja": "異常音のサンプル"},
    "upload": {"en": "My own file", "ja": "自分のファイル"},
    "choose": {"en": "Sound file (WAV, FLAC, OGG or MP3, up to 10 MB)", "ja": "音声ファイル（WAV・FLAC・OGG・MP3、10MBまで）"},
    "upload_note": {
        "en": "It knows only these 16 machines, so a recording of any other machine will probably be called unusual. "
        "Your file is scored and not saved. Only the first minute is used.",
        "ja": "学習しているのはこの16台だけです。ほかの機械の録音は、正常でも異音と判定される可能性が高いです。"
        "ファイルは判定にだけ使い、保存しません。使うのは最初の1分間です。",
    },
    "alarm": {"en": "Unusual sound", "ja": "異音あり"},
    "ok": {"en": "Sounds normal", "ja": "正常"},
    "score": {"en": "Strangeness: {:.2f} times the alarm limit", "ja": "異常度：しきい値の{:.2f}倍"},
    "right": {"en": "The dataset agrees: this recording is {}.", "ja": "データセットの正解も「{}」です。"},
    "wrong": {
        "en": "The detector is wrong here. The dataset says this recording is {}.",
        "ja": "この判定は誤りです。データセットの正解は「{}」です。",
    },
    "truth_normal": {"en": "normal", "ja": "正常"},
    "truth_anomaly": {"en": "faulty", "ja": "異常"},
    "where": {
        "en": "The biggest difference from a normal recording is between {:,.0f} and {:,.0f} Hz, where it is up to {:.0f} dB {}.",
        "ja": "正常な録音との差が最も大きいのは{:,.0f}〜{:,.0f}Hzで、正常時より最大{:.0f}dB{}なっています。",
    },
    "louder": {"en": "louder", "ja": "大きく"},
    "quieter": {"en": "quieter", "ja": "小さく"},
    "spectrogram": {"en": "Sound over time", "ja": "音の時間変化"},
    "seconds": {"en": "Seconds", "ja": "時間（秒）"},
    "pitch": {"en": "Pitch (Hz)", "ja": "周波数（Hz）"},
    "card": {"en": "What to check first", "ja": "現場対応ガイド"},
    "card_note": {
        "en": "These are the faults recorded for this type of machine in the MIMII dataset paper. "
        "The detector hears that something changed. It can't tell which fault it is.",
        "ja": "MIMIIデータセットの論文で、この種類の機械について記録された異常の例です。"
        "判定できるのは音の変化だけで、故障の原因は特定できません。",
    },
    "report": {"en": "Incident report", "ja": "異常報告書"},
    "pdf": {"en": "Download as PDF", "ja": "PDFをダウンロード"},
    "csv": {"en": "Download as CSV", "ja": "CSVをダウンロード"},
    "trust": {"en": "How far to trust it", "ja": "判定の精度"},
    "trust_note": {
        "en": "On recordings it had never heard, it caught {caught}% of this machine's faults and raised "
        "a false alarm on {false_alarms}% of the normal clips.",
        "ja": "学習に使っていない録音で試したところ、この機械の異常の{caught}%を検出し、"
        "正常な録音の{false_alarms}%で誤報を出しました。",
    },
    "credit": {
        "en": "Recordings: [DCASE 2020 Task 2](https://zenodo.org/records/3678171), from the MIMII dataset, "
        "CC BY-NC-SA 4.0. Samples were picked at random.",
        "ja": "録音：[DCASE 2020 Task 2](https://zenodo.org/records/3678171)（MIMIIデータセット）、"
        "CC BY-NC-SA 4.0。サンプルは無作為に選びました。",
    },
    "bad_file": {
        "en": "This file can't be read as sound. Try a WAV, FLAC, OGG or MP3 file.",
        "ja": "音声ファイルとして読み込めません。WAV・FLAC・OGG・MP3のファイルをお試しください。",
    },
    "too_short": {"en": "This recording is too short. Use at least one second.", "ja": "録音が短すぎます。1秒以上の録音を使ってください。"},
    "silent": {"en": "This recording is silent. Check the microphone.", "ja": "録音に音が入っていません。マイクを確認してください。"},
    "time": {"en": "Checked at", "ja": "判定日時"},
    "machine": {"en": "Machine", "ja": "設備名"},
    "verdict": {"en": "Verdict", "ja": "判定"},
    "strangeness": {"en": "Strangeness (1.00 = alarm limit)", "ja": "異常度（1.00＝しきい値）"},
    "finding": {"en": "What was heard", "ja": "現象"},
    "own_file": {"en": "Uploaded file", "ja": "アップロードされたファイル"},
    "inspector": {"en": "Inspected by", "ja": "点検者"},
    "action": {"en": "Action taken", "ja": "処置内容"},
}


def translate(key, language, *args, **values):
    text = TEXT[key][language]
    return text.format(*args, **values) if args or values else text
