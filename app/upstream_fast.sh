#!/usr/bin/env bash
set -euo pipefail
# @@@TITLE@@@
# 生成时间：@@@CREATED@@@
# 输入类型：@@@DATA_DESC@@@
# 分析模式：@@@MODE@@@
# 输出 BAM、索引、质控报告与保留 GT:AD:ADF:ADR 的 VCF。使用 bash 运行。
@@@CONFIG@@@

for root in "$HOME/miniforge3" "$HOME/miniconda3" "$HOME/mambaforge" "$HOME/anaconda3"; do
    if [ -f "$root/etc/profile.d/conda.sh" ]; then
        source "$root/etc/profile.d/conda.sh"
        if conda activate "$CONDA_ENV" >/dev/null 2>&1; then break; fi
    fi
done
export LC_ALL=C
START=$SECONDS
echo "@@UPSTAGE:check@@ 检查输入、线程和内存预算，$DATA_TYPE / $ALIGNER"
tools=(samtools bcftools tabix "$ALIGNER" flock)
if [ "$RUN_FASTP" = true ]; then tools+=(fastp); fi
for tool in "${tools[@]}"; do
    command -v "$tool" >/dev/null || { echo "[ERROR] 缺少 $tool，请检查 $CONDA_ENV 环境" >&2; exit 1; }
done
REQ_FILES=("$REF_FASTA" "$S2_R1" "$S2_R2")
TWO_NEW=false
if [ "$SINGLE_BULK_MODE" != true ]; then
    if [ -n "$S1_REUSED_BAM" ]; then
        REQ_FILES+=("$S1_REUSED_BAM")
    else
        REQ_FILES+=("$S1_R1" "$S1_R2")
        TWO_NEW=true
    fi
fi
for f in "${REQ_FILES[@]}"; do
    [ -f "$f" ] && [ -s "$f" ] && [ -r "$f" ] || { echo "[ERROR] 文件不存在、不可读或为空 $f" >&2; exit 1; }
done
mkdir -p "$OUT_DIR"/{ref,clean_fastq,qc/fastp,qc/bam,bam,vcf,logs}
OUT_DIR=$(realpath "$OUT_DIR")
exec 9>"$OUT_DIR/.phenobsa.lock"
flock -n 9 || { echo "[ERROR] 另一任务正在使用此输出目录，请更换目录或稍后重试。" >&2; exit 1; }
# 记录主进程 PID，供图形界面取消任务时精准终止整棵进程树。
echo "$$" > "$OUT_DIR/.phenobsa.pid"

FAST_TMP_ROOT=""
LOCAL_LOG_DIR=$(mktemp -d /tmp/phenobsa-logs.XXXXXXXX 2>/dev/null || mktemp -d "$OUT_DIR/logs/job.XXXXXXXX")
sync_local_logs() {
    cp -f "$LOCAL_LOG_DIR"/*.log "$OUT_DIR/logs/" 2>/dev/null || true
}
cleanup_fast_tmp() {
    rm -f -- "$OUT_DIR/.phenobsa.pid"
    sync_local_logs
    rm -rf -- "$LOCAL_LOG_DIR"
    if [ -n "$FAST_TMP_ROOT" ]; then rm -rf -- "$FAST_TMP_ROOT"; fi
}
dump_error_diagnostics() {
    local rc=$1
    echo "[ERROR] 上游处理失败，退出码 $rc，行号 ${BASH_LINENO[0]:-?}" >&2
    df -h "$OUT_DIR" /tmp >&2 || true
    free -h >&2 || true
    for lf in "$LOCAL_LOG_DIR"/*.log; do
        if [ -s "$lf" ]; then echo "--- $(basename "$lf") ---" >&2; tail -n 8 "$lf" >&2 || true; fi
    done
    exit "$rc"
}
trap cleanup_fast_tmp EXIT
set -E
trap 'rc=$?; if (( BASH_SUBSHELL == 0 )); then dump_error_diagnostics "$rc"; fi' ERR

# Keep a single CPU budget for mapping, concurrent samples and variant calling.
HOST_NPROC=$(nproc 2>/dev/null || echo 1)
if [ -r /sys/fs/cgroup/cpu.max ]; then
    read -r quota period < /sys/fs/cgroup/cpu.max
    if [[ "$quota" =~ ^[0-9]+$ ]] && (( period > 0 )); then
        cap=$(( (quota+period-1)/period ))
        if (( cap > 0 && cap < HOST_NPROC )); then HOST_NPROC=$cap; fi
    fi
fi
CPU=$HOST_NPROC
if (( REQ_THREADS > 0 && REQ_THREADS < CPU )); then CPU=$REQ_THREADS; fi
if (( CPU < 1 )); then CPU=1; fi
available_mb() {
    local mb max current cache spare
    mb=$(awk '/^MemAvailable:/ {print int($2/1024)}' /proc/meminfo 2>/dev/null || true)
    if ! [[ "$mb" =~ ^[0-9]+$ ]]; then mb=2048; fi
    if [ -r /sys/fs/cgroup/memory.max ] && [ -r /sys/fs/cgroup/memory.current ]; then
        max=$(< /sys/fs/cgroup/memory.max)
        if [[ "$max" =~ ^[0-9]+$ ]]; then
            current=$(< /sys/fs/cgroup/memory.current)
            cache=$(awk '/^inactive_file / {print $2}' /sys/fs/cgroup/memory.stat 2>/dev/null || echo 0)
            spare=$(( (max-current+cache)/1048576 ))
            if (( spare < mb )); then mb=$spare; fi
        fi
    fi
    echo "$(( mb>0 ? mb : 0 ))"
}
AVAIL_RAM_MB=$(available_mb)
# Avoid putting both samples' temporary blocks on a small WSL backing disk.
INPUT_MB=$(stat -Lc '%s' -- "${REQ_FILES[@]}" | awk '{s+=$1}END{print int(s/1048576)+1}')
# 上报输入测序数据总体积（不含参考基因组），供界面估算真实进度与剩余时间。
FASTQ_INPUT_MB=$(stat -Lc '%s' -- "${REQ_FILES[@]:1}" | awk '{s+=$1}END{print int(s/1048576)+1}')
echo "@@UPMETA:input_mb=${FASTQ_INPUT_MB}@@"
if [ "$USE_NATIVE_FAST_TMP" = true ] && [ -w /tmp ]; then
    tmp_free=$(df -Pm /tmp | awk 'NR==2 {print $4}')
    if (( tmp_free > INPUT_MB*5/2 + 2048 )); then
        FAST_TMP_ROOT=$(mktemp -d /tmp/phenobsa-sort.XXXXXXXX)
    fi
fi
TMP_BASE=${FAST_TMP_ROOT:-$OUT_DIR/bam}

# Verify every index component against the FASTA and serialize builders on shared references.
echo "@@UPSTAGE:index@@ @@@STEP_INDEX@@@ 准备参考基因组索引"
REF_REAL=$(realpath "$REF_FASTA")
REF_MB=$(( $(stat -Lc %s "$REF_REAL")/1048576+1 ))
REF_DIR=$(dirname "$REF_REAL")
REF_LINK="$REF_REAL"
# WSL2 下 /mnt/<盘符> 走 9P 跨系统文件协议，随机读写比原生 ext4 慢数倍。
# 空间允许时把参考基因组及其比对索引缓存到 Linux 原生 ext4，后续任务永久复用。
if [ "${USE_WSL_REF_CACHE:-false}" = true ] && [[ "$REF_REAL" == /mnt/* ]]; then
    cache_root="${HOME:-/tmp}/.cache/phenobsa_ref"
    if mkdir -p "$cache_root" 2>/dev/null; then
        ext4_free=$(df -Pm "$cache_root" | awk 'NR==2 {print $4}')
        if [[ "$ext4_free" =~ ^[0-9]+$ ]] && (( ext4_free > REF_MB*8+4096 )); then
            ref_sig=$(stat -Lc '%n|%s|%y' "$REF_REAL" | sha256sum | cut -c1-16)
            cache_dir="$cache_root/$ref_sig"
            cache_fa="$cache_dir/$(basename "$REF_REAL")"
            mkdir -p "$cache_dir"
            exec 7>"$cache_dir/.copy.lock"
            flock 7
            if [ ! -s "$cache_dir/.copied.done" ] || [ "$(stat -Lc %s "$cache_fa" 2>/dev/null || echo 0)" != "$(stat -Lc %s "$REF_REAL")" ]; then
                rm -f "$cache_dir/.copied.done"
                if cp -f "$REF_REAL" "$cache_fa.partial"; then
                    mv -f "$cache_fa.partial" "$cache_fa"
                    date -u > "$cache_dir/.copied.done"
                else
                    rm -f "$cache_fa.partial"
                fi
            fi
            exec 7>&-
            if [ -s "$cache_dir/.copied.done" ] && [ -s "$cache_fa" ]; then
                REF_LINK="$cache_fa"
                REF_DIR="$cache_dir"
                echo "[原生索引缓存] 已启用 WSL2 ext4 参考索引缓存：$REF_LINK"
            fi
        fi
    fi
fi
case "$ALIGNER" in
    minibwa) suffixes=(l2b mbw); RESERVE_MB=$((1700+REF_MB*3)) ;;
    bwa-mem2) suffixes=(0123 amb ann bwt.2bit.64 pac); RESERVE_MB=$((2250+REF_MB*5)) ;;
    bwa) suffixes=(amb ann bwt pac sa); RESERVE_MB=$((1300+REF_MB*2)) ;;
esac
ref_check() {
    local ext
    for ext in "$@"; do
        [[ -s "$REF_LINK.$ext" && ! "$REF_REAL" -nt "$REF_LINK.$ext" ]] || return 1
    done
}
if ! ref_check fai "$ALIGNER.done" "${suffixes[@]}"; then
    ref_free=$(df -Pm "$REF_DIR" | awk 'NR==2 {print $4}')
    if [ ! -w "$REF_DIR" ] || (( ref_free < REF_MB*6+1024 )); then
        ref_key=$(printf '%s' "$REF_REAL" | sha256sum | cut -c1-16)
        REF_LINK="$OUT_DIR/ref/$ref_key.fa"
        if [ ! -e "$REF_LINK" ] || { [ -L "$REF_LINK" ] && [ ! "$REF_REAL" -ef "$REF_LINK" ]; }; then
            ln -sf "$REF_REAL" "$REF_LINK" || cp -f "$REF_REAL" "$REF_LINK"
        elif [ ! -L "$REF_LINK" ] && [ "$REF_REAL" -nt "$REF_LINK" ]; then
            cp -f "$REF_REAL" "$REF_LINK"
        fi
    fi
    exec 8>"$REF_LINK.phenobsa.lock"
    flock 8
    if ! ref_check fai; then
        samtools faidx "$REF_LINK"
    fi
    if ! ref_check "$ALIGNER.done" "${suffixes[@]}"; then
        rm -f "$REF_LINK.$ALIGNER.done"
        case "$ALIGNER" in
            minibwa)
                IDX=(minibwa index -t "$CPU")
                if (( REF_MB*19+768 > AVAIL_RAM_MB )) && minibwa index --help 2>&1 | grep -E ' -l +low-memory' >/dev/null; then
                    IDX+=(-l)
                    echo "[索引] 可用内存较少，使用 minibwa 低内存建索引。"
                fi ;;
            bwa-mem2) IDX=(bwa-mem2 index) ;;
            bwa) IDX=(bwa index) ;;
        esac
        "${IDX[@]}" "$REF_LINK" 2>&1 | tee "$LOCAL_LOG_DIR/ref_index.log"
        ref_check "${suffixes[@]}" || { echo "[ERROR] 比对索引不完整" >&2; exit 1; }
        date -u > "$REF_LINK.$ALIGNER.done"
    fi
    exec 8>&-
else
    echo "[索引复用] 已核验 $ALIGNER 索引"
fi
BAM_EXT=bai
VCF_EXT=tbi
if awk '$2 >= 536870912 {large=1} END{exit !large}' "$REF_LINK.fai"; then
    BAM_EXT=csi
    VCF_EXT=csi
fi
INDEX_END=$SECONDS
AVAIL_RAM_MB=$(available_mb)
if [ "$RUN_FASTP" = true ]; then RESERVE_MB=$((RESERVE_MB+1200)); fi
# Reserve the index, read batches, fastp buffers and operating-system headroom before sorting.
JOBS=1
if [ "$TWO_NEW" = true ] && [ "$PARALLEL_SAMPLES" = true ] &&
   (( CPU >= 8 && AVAIL_RAM_MB >= 1024+2*(RESERVE_MB+896) )); then
    JOBS=2
fi
SLOT=$((CPU/JOBS))
REMAIN_MB=$(( (AVAIL_RAM_MB-768)/JOBS - RESERVE_MB ))
SORT_THREADS=$(( SLOT>=16 ? 4 : (SLOT>=8 ? 3 : (SLOT>=4 ? 2 : 1)) ))
while (( SORT_THREADS > 1 && REMAIN_MB < SORT_THREADS*320 )); do SORT_THREADS=$((SORT_THREADS-1)); done
SAFE_SORT_MB=$(( REMAIN_MB*70/100/SORT_THREADS ))
if (( SAFE_SORT_MB > 3072 )); then SAFE_SORT_MB=3072; fi
if (( SAFE_SORT_MB < 64 )); then SAFE_SORT_MB=64; fi
if [[ "$SORT_MEM" =~ ^([1-9][0-9]*)([MG])$ ]]; then
    limit=${BASH_REMATCH[1]}
    if [ "${BASH_REMATCH[2]}" = G ]; then limit=$((limit*1024)); fi
    if (( SAFE_SORT_MB > limit )); then SAFE_SORT_MB=$limit; fi
fi
SAFE_SORT_MEM="${SAFE_SORT_MB}M"
IO_THREADS=$(( SLOT>=12 ? 3 : (SLOT>=5 ? 2 : (SLOT>=2 ? 1 : 0)) ))
# The mapping phase dominates CPU use. Sorting/encoding peak after mapping.
THREADS=$SLOT
# Multiple fastp stdout writers may reorder read pairs, which can slightly change mpileup depth capping.
# Strict-order mode keeps one writer; the default uses several threads so fastp does not starve the aligner.
FASTP_THREADS=1
STREAM=false
if [ "$RUN_FASTP" = true ] && [ "$KEEP_CLEAN" != true ] && (( REMAIN_MB >= 256 )); then
    STREAM=true
fi
if [ "$STREAM" = true ] && [ "${FASTP_STRICT_ORDER:-false}" != true ]; then
    FASTP_THREADS=$(( SLOT>=8 ? 4 : (SLOT>=4 ? 2 : 1) ))
fi
PIPE_THREADS=$(( SLOT>=8 ? 2 : 1 ))
if [ "$RUN_FASTP" = true ] && [ "$STREAM" = false ]; then
    FASTP_THREADS=$((SLOT<8 ? SLOT : 8))
fi
echo "[调度] CPU $CPU/$HOST_NPROC · 可用 ${AVAIL_RAM_MB} MiB · $JOBS 路样本 · 每路比对 $THREADS 线程 · 排序 ${SORT_THREADS}×$SAFE_SORT_MEM · fastp 流式 $STREAM · 排序目录 $TMP_BASE"
{
    echo "Generated: $(date -u)"
    echo "DataType: $DATA_TYPE | RunFastp: $RUN_FASTP | Aligner: $ALIGNER | SingleBulk: $SINGLE_BULK_MODE | ReuseWtBam: ${S1_REUSED_BAM:-none}"
    echo "CPU: $CPU | AvailRAM_MB: $AVAIL_RAM_MB | Jobs: $JOBS | MapThreads: $THREADS | SortThreads: $SORT_THREADS | SafeSortMem: $SAFE_SORT_MEM"
    echo "FastpStream: $STREAM | KeepClean: $KEEP_CLEAN | WorkDir: $OUT_DIR"
    echo "Sample1Name: $S1_NAME | Sample1Bam: ${S1_BAM_STEM:-$S1_NAME} | Sample1R1: ${S1_R1:-none}"
    echo "Sample2Name: $S2_NAME | Sample2Bam: ${S2_BAM_STEM:-$S2_NAME} | Sample2R1: ${S2_R1:-none}"
    echo "RefFasta: $REF_FASTA"
    ls -lh -- "${REQ_FILES[@]}"
} > "$OUT_DIR/qc/input_fastq_audit.txt"

# Metadata-only resume keys avoid another read through multi-GB input files.
# Only records published by a completed run of this pipeline are eligible.
signature() { stat -Lc '%n|%s|%y|%i' -- "$@" | sha256sum | cut -d' ' -f1; }
put_key() { printf '%s\n' "$2" > "$1.new"; mv -f "$1.new" "$1"; }
matches_key() { [[ -s "$1" && "$(< "$1")" = "$2" ]]; }
ref_stamp=$(signature "$REF_REAL" "$(command -v "$ALIGNER")" "$(command -v samtools)")
qc_stamp="bypass"
if [ "$RUN_FASTP" = true ]; then qc_stamp=$(signature "$(command -v fastp)"); fi

# Use one fastp option list for both the streamed and the saved-FASTQ route.
run_qc() {
    fastp -i "$RAW_R1" -I "$RAW_R2" "$@" \
        -q 20 -l 50 --cut_front --cut_tail --cut_window_size 4 --cut_mean_quality 15 \
        --detect_adapter_for_pe -w "$FASTP_THREADS" \
        -h "$QC_PREFIX.fastp.html" -j "$QC_PREFIX.fastp.json" 2> "$LOCAL_LOG_DIR/$SM.fastp.log"
}
map_reads() {
    if [ "$STREAM" = true ]; then
        case "$ALIGNER" in
            minibwa) run_qc --stdout | minibwa map -t "$THREADS" "$REF_LINK" - ;;
            bwa|bwa-mem2) run_qc --stdout | "$ALIGNER" mem -p -t "$THREADS" "$REF_LINK" - ;;
        esac
    else
        case "$ALIGNER" in
            minibwa) minibwa map -t "$THREADS" "$REF_LINK" "$IN_R1" "$IN_R2" ;;
            bwa|bwa-mem2) "$ALIGNER" mem -t "$THREADS" "$REF_LINK" "$IN_R1" "$IN_R2" ;;
        esac
    fi
}

process_sample() {
    local SM=$1 RAW_R1=$2 RAW_R2=$3 IN_R1=$2 IN_R2=$3 BAM_STEM=${4:-$1}
    local FINAL_BAM="$OUT_DIR/bam/$BAM_STEM.markdup.bam" QC_PREFIX="$OUT_DIR/qc/fastp/$SM"
    local STATS="$OUT_DIR/qc/bam/$SM" TMP_PREFIX="$TMP_BASE/$SM.tmp"
    local CLN_R1="$OUT_DIR/clean_fastq/$SM.clean.R1.fq.gz" CLN_R2="$OUT_DIR/clean_fastq/$SM.clean.R2.fq.gz"
    local PART="$FINAL_BAM.partial" KEY="$FINAL_BAM.complete" BEGIN=$SECONDS
    local input_stamp qc_key bam_key
    input_stamp=$(signature "$RAW_R1" "$RAW_R2")
    qc_key="qc2|$qc_stamp|$input_stamp"
    bam_key="map2|$ref_stamp|$qc_key|$ALIGNER|$KEEP_CLEAN|$BAM_EXT"
    if [ -s "$FINAL_BAM" ] && [ -s "$FINAL_BAM.$BAM_EXT" ] && [ -s "$STATS.flagstat.txt" ] &&
       matches_key "$KEY" "$bam_key|$(signature "$FINAL_BAM" "$FINAL_BAM.$BAM_EXT")" &&
       { [ "$RUN_FASTP" != true ] || { [ -s "$QC_PREFIX.fastp.json" ] && [ -s "$QC_PREFIX.fastp.html" ]; }; } &&
       { [ "$KEEP_CLEAN" != true ] || { [ -s "$CLN_R1" ] && [ -s "$CLN_R2" ]; }; } &&
       samtools quickcheck -v "$FINAL_BAM"; then
        echo "[续跑跳过] $SM 的比对输入和完整性检查通过"
        return 0
    fi
    rm -f "$KEY" "$PART" "$PART.bai" "$PART.csi" "${TMP_PREFIX}_sort"*.bam "${TMP_PREFIX}_markdup"*
    if [ "$STREAM" = true ]; then
        echo "@@UPSTAGE:fastp@@ @@@STEP_QC@@@ $SM 质控后通过管道送入比对器，不写中间 FASTQ"
    elif [ "$RUN_FASTP" = true ]; then
        echo "@@UPSTAGE:fastp@@ @@@STEP_QC@@@ $SM 分步质控，保留清洗后的 FASTQ"
        if [ -s "$CLN_R1" ] && [ -s "$CLN_R2" ] && [ -s "$QC_PREFIX.fastp.json" ] && [ -s "$QC_PREFIX.fastp.html" ] &&
           matches_key "$QC_PREFIX.saved" "$qc_key|$(signature "$CLN_R1" "$CLN_R2")"; then
            echo "[续跑跳过] $SM 已完成清洗"
        else
            rm -f "$QC_PREFIX.saved"
            run_qc -z 1 -o "$CLN_R1.partial.gz" -O "$CLN_R2.partial.gz"
            test -s "$CLN_R1.partial.gz"
            test -s "$CLN_R2.partial.gz"
            mv -f "$CLN_R1.partial.gz" "$CLN_R1"
            mv -f "$CLN_R2.partial.gz" "$CLN_R2"
            put_key "$QC_PREFIX.saved" "$qc_key|$(signature "$CLN_R1" "$CLN_R2")"
        fi
        IN_R1=$CLN_R1
        IN_R2=$CLN_R2
    else
        echo "[Clean Data 直连 / fastp 关闭] $SM 直接读取双端 FASTQ"
    fi
    echo "@@UPSTAGE:align@@ @@@STEP_ALIGN@@@ $SM 使用 $ALIGNER 比对、排序、去重并同步建索引"
    # /dev/stdout##idx## lets HTSlib index the exact BGZF bytes written to tee.
    # Every data consumer is a member of the pipefail pipeline, including flagstat.
    {
        map_reads 2> >(tee "$LOCAL_LOG_DIR/$SM.align.log" | awk -v sm="$SM" '
            /mapped [0-9]+ bp/ {
                for (i=1; i<=NF; i++) if ($i=="mapped") { bp += $(i+1); break }
                if (++n==1 || n%5==0) {printf "[比对进度] %s %.2f Gb\n",sm,bp/1e9; fflush()}
            }' >&3) \
        | samtools fixmate -@ "$PIPE_THREADS" -u -m - - 2> "$LOCAL_LOG_DIR/$SM.fixmate.log" \
        | samtools sort -u -m "$SAFE_SORT_MEM" -@ "$SORT_THREADS" -T "${TMP_PREFIX}_sort" - 2> "$LOCAL_LOG_DIR/$SM.sort.log" \
        | samtools markdup -@ "$PIPE_THREADS" -u -r -f "$STATS.markdup.stats" -T "${TMP_PREFIX}_markdup" - - 2> "$LOCAL_LOG_DIR/$SM.markdup.log" \
        | samtools view -b -@ "$IO_THREADS" -f 2 -F 2048 -1 --write-index \
            -o "/dev/stdout##idx##$PART.$BAM_EXT" - 2> "$LOCAL_LOG_DIR/$SM.view.log" \
        | tee "$PART" \
        | samtools flagstat -@ "$PIPE_THREADS" - > "$STATS.flagstat.partial" 2> "$LOCAL_LOG_DIR/$SM.flagstat.log"
    } 3>&1
    samtools quickcheck -v "$PART"
    test -s "$PART.$BAM_EXT"
    test -s "$STATS.flagstat.partial"
    if [ "$RUN_FASTP" = true ]; then test -s "$QC_PREFIX.fastp.json"; test -s "$QC_PREFIX.fastp.html"; fi
    if grep -Eq 'different number of records|failed to parse the (first )?FASTA/FASTQ|paired reads have different names' "$LOCAL_LOG_DIR/$SM.align.log"; then
        echo "[ERROR] $SM 输入不完整或双端不匹配，请检查 R1/R2。" >&2
        return 1
    fi
    if ! awk 'NR==1 && $1+$3>0 {ok=1}END{exit !ok}' "$STATS.flagstat.partial"; then
        echo "[ERROR] $SM 未得到有效的成对比对记录，请检查数据、参考序列和质控报告。" >&2
        return 1
    fi
    rm -f "$FINAL_BAM.bai" "$FINAL_BAM.csi"
    mv -f "$PART" "$FINAL_BAM"
    mv -f "$PART.$BAM_EXT" "$FINAL_BAM.$BAM_EXT"
    mv -f "$STATS.flagstat.partial" "$STATS.flagstat.txt"
    put_key "$KEY" "$bam_key|$(signature "$FINAL_BAM" "$FINAL_BAM.$BAM_EXT")"
    echo "[完成] $SM 比对与质控用时 $((SECONDS-BEGIN)) 秒，$FINAL_BAM"
}

BAM1="$OUT_DIR/bam/${S1_BAM_STEM:-$S1_NAME}.markdup.bam"
BAM2="$OUT_DIR/bam/${S2_BAM_STEM:-$S2_NAME}.markdup.bam"
if [ "$SINGLE_BULK_MODE" = true ]; then
    BAM1=""
    echo "[单样本] 仅处理 $S2_NAME"
elif [ -n "$S1_REUSED_BAM" ]; then
    echo "@@UPSTAGE:align@@ 正在核对复用 BAM 的染色体名称、顺序、长度和索引"
    samtools quickcheck -v "$S1_REUSED_BAM"
    samtools view -H "$S1_REUSED_BAM" | awk -F'\t' '/^@SQ/ {
        sn=ln=""; for(i=2;i<=NF;i++) {if($i~/^SN:/) sn=substr($i,4); if($i~/^LN:/) ln=substr($i,4)}
        print sn "\t" ln
    }' > "$LOCAL_LOG_DIR/wt.dict"
    cut -f1,2 "$REF_LINK.fai" > "$LOCAL_LOG_DIR/ref.dict"
    cmp -s "$LOCAL_LOG_DIR/wt.dict" "$LOCAL_LOG_DIR/ref.dict" ||
        { echo "[ERROR] 复用 BAM 与参考序列字典不一致。请核对参考基因组版本。" >&2; exit 1; }
    BAM1="$S1_REUSED_BAM"
    idx_ok=false
    for idx in "$BAM1.$BAM_EXT" "${BAM1%.bam}.$BAM_EXT" "$BAM1.csi" "${BAM1%.bam}.csi"; do
        if [[ -s "$idx" && ! "$BAM1" -nt "$idx" ]]; then idx_ok=true; break; fi
    done
    if [ "$idx_ok" = false ]; then
        BAM1="$OUT_DIR/bam/$S1_NAME.reused.bam"
        ln -sf "$(realpath "$S1_REUSED_BAM")" "$BAM1"
        rm -f "$BAM1.bai" "$BAM1.csi"
        if [ "$BAM_EXT" = csi ]; then
            samtools index -c -@ "$IO_THREADS" "$BAM1"
        else
            samtools index -@ "$IO_THREADS" "$BAM1"
        fi
    fi
    echo "[复用] 跳过 $S1_NAME 比对"
fi
if (( JOBS == 2 )); then
    process_sample "$S1_NAME" "$S1_R1" "$S1_R2" "${S1_BAM_STEM:-$S1_NAME}" & p1=$!
    process_sample "$S2_NAME" "$S2_R1" "$S2_R2" "${S2_BAM_STEM:-$S2_NAME}" & p2=$!
    # Reap both children before cleaning temporary directories or starting variant calling.
    rc=0
    wait "$p1" || rc=$?
    wait "$p2" || rc=$?
    if (( rc != 0 )); then (exit "$rc"); fi
else
    if [ "$TWO_NEW" = true ]; then process_sample "$S1_NAME" "$S1_R1" "$S1_R2" "${S1_BAM_STEM:-$S1_NAME}"; fi
    process_sample "$S2_NAME" "$S2_R1" "$S2_R2" "${S2_BAM_STEM:-$S2_NAME}"
fi
ALIGN_END=$SECONDS
sync_local_logs
echo "[计时] 质控与比对阶段共 $((ALIGN_END-INDEX_END)) 秒"

# Keep the sample and reference order fixed, even when work finishes out of order.
FINAL_VCF="$OUT_DIR/vcf/${VCF_FILENAME:-mutmap_input.vcf.gz}"
CHUNKS=""
if [ "$SINGLE_BULK_MODE" = true ]; then BAM_ARGS=("$BAM2"); else BAM_ARGS=("$BAM1" "$BAM2"); fi
call_key=$(signature "$REF_REAL" "${BAM_ARGS[@]}" "$(command -v bcftools)")
call_key="vcf3|$call_key|$MIN_MQ|$MIN_BQ|$ADJUST_MQ|$SKIP_INDELS|$VCF_EXT"
# call_variants DEST FORMAT BCFTOOLS_THREADS LOG_BASE [mpileup region args...]
# Every call writes to its own log files so parallel chunks never interleave messages.
call_variants() {
    local dest=$1 fmt=$2 n=$3 lb=$4
    shift 4
    local extra=()
    if [ "$SKIP_INDELS" = true ]; then extra+=(-I); fi
    local BAM_ARGS=("$BAM1" "$BAM2")
    if [ "$SINGLE_BULK_MODE" = true ]; then BAM_ARGS=("$BAM2"); fi
    bcftools mpileup "$@" -a AD,ADF,ADR -B -d 500 \
        -q "$MIN_MQ" -Q "$MIN_BQ" -C "$ADJUST_MQ" "${extra[@]}" \
        --ignore-RG -Ou -f "$REF_LINK" "${BAM_ARGS[@]}" 2>> "$lb.mpileup.clog" \
    | bcftools call -vm -Ou 2>> "$lb.call.clog" \
    | bcftools filter --threads "$n" -i "INFO/MQ>=$MIN_MQ && N_ALT==1" \
        "$fmt" -o "$dest" 2>> "$lb.filter.clog"
}
# call_one_chunk IDX BED_FILE LABEL: one equal-length genomic block, written atomically so it can resume.
call_one_chunk() {
    local idx=$1 bed=$2 label=$3 chunk="$CHUNKS/$1.bcf"
    if [ -s "$chunk" ] && [ -f "$chunk.done" ]; then return 0; fi
    rm -f "$chunk.done" "$chunk.tmp"
    if ! call_variants "$chunk.tmp" -Ob 0 "$LOCAL_LOG_DIR/chunk_$idx" -R "$bed"; then
        echo "[ERROR] 变异检测区块 $label 失败，日志末尾：" >&2
        local lf
        for lf in "$LOCAL_LOG_DIR/chunk_$idx".*.clog; do
            if [ -s "$lf" ]; then tail -n 5 "$lf" >&2 || true; fi
        done
        return 1
    fi
    mv -f "$chunk.tmp" "$chunk"
    touch "$chunk.done"
    echo "[变异检测进度] ($((10#$idx))/$N_CHUNKS) $label 完成"
}
echo "@@UPSTAGE:call@@ @@@STEP_CALL@@@ 执行变异检测"
if [ -s "$FINAL_VCF" ] && [ -s "$FINAL_VCF.$VCF_EXT" ] &&
   matches_key "$FINAL_VCF.complete" "$call_key|$(signature "$FINAL_VCF" "$FINAL_VCF.$VCF_EXT")"; then
    echo "[续跑跳过] VCF 与输入及参数匹配"
else
    rm -f "$FINAL_VCF.complete"
    N_CONTIGS=$(wc -l < "$REF_LINK.fai")
    GENOME_BP=$(awk -F'\t' '{s+=$2}END{print s+0}' "$REF_LINK.fai")
    LONGEST_BP=$(awk -F'\t' '$2>m{m=$2}END{print m+0}' "$REF_LINK.fai")
    CALL_JOBS=$(( CPU<32 ? CPU : 32 ))
    cap=$(( $(available_mb)/1024 ))
    if (( CALL_JOBS>cap )); then CALL_JOBS=$cap; fi
    N_CHUNKS=0
    PACK=1
    if (( CALL_JOBS>=2 )); then
        # Equal-length blocks (2-10 Mb) remove the long-chromosome tail and the old 64-contig limit.
        if (( GENOME_BP<=500000 )); then
            TARGET_BP=$LONGEST_BP; PACK=0
        else
            TARGET_BP=$(( GENOME_BP/(CALL_JOBS*3) ))
            if (( TARGET_BP<2000000 )); then TARGET_BP=2000000; fi
            if (( TARGET_BP>10000000 )); then TARGET_BP=10000000; fi
        fi
        CHUNKS="$OUT_DIR/vcf/chunks/$(printf '%s' "$call_key|$TARGET_BP|$PACK" | sha256sum | cut -c1-20)"
        mkdir -p "$CHUNKS"
        rm -f "$CHUNKS"/*.bed "$CHUNKS/tasks.tsv" "$CHUNKS/list.txt"
        # BED blocks keep FASTA order. Long contigs are cut into windows; short ones are packed together.
        N_CHUNKS=$(awk -F'\t' -v T="$TARGET_BP" -v D="$CHUNKS" -v PACK="$PACK" '
            function close_cur() {
                if (nseg > 0) {
                    close(bed)
                    lab = first
                    if (nseg > 1) lab = lab "(+" (nseg-1) " contigs)"
                    printf "%05d\t%s\t%s\n", idx, bed, lab > (D "/tasks.tsv")
                    nseg = 0; acc = 0
                }
            }
            {
                name = $1; len = $2 + 0
                if (len > T) {
                    close_cur()
                    for (s = 0; s < len; s += T) {
                        e = s + T; if (e > len) e = len
                        idx++
                        b = sprintf("%s/%05d.bed", D, idx)
                        printf "%s\t%.0f\t%.0f\n", name, s, e > b
                        close(b)
                        printf "%05d\t%s\t%s:%.0f-%.0f\n", idx, b, name, s+1, e > (D "/tasks.tsv")
                    }
                } else {
                    if (nseg == 0) {
                        idx++
                        bed = sprintf("%s/%05d.bed", D, idx)
                        first = name
                    }
                    printf "%s\t0\t%.0f\n", name, len >> bed
                    nseg++; acc += len
                    if (PACK == 0 || acc >= T) close_cur()
                }
            }
            END { close_cur(); print idx + 0 }' "$REF_LINK.fai")
    fi
    if (( CALL_JOBS>=2 && N_CHUNKS>=2 )); then
        if (( CALL_JOBS>N_CHUNKS )); then CALL_JOBS=$N_CHUNKS; fi
        echo "[变异检测] 基因组 $GENOME_BP bp / $N_CONTIGS 条序列，切分 $N_CHUNKS 个区块，$CALL_JOBS 路并行"
        export -f call_one_chunk call_variants
        export CHUNKS LOCAL_LOG_DIR REF_LINK BAM1 BAM2 SINGLE_BULK_MODE MIN_MQ MIN_BQ ADJUST_MQ SKIP_INDELS N_CHUNKS
        awk -F'\t' '{printf "%s%c%s%c%s%c",$1,0,$2,0,$3,0}' "$CHUNKS/tasks.tsv" \
            | xargs -0 -P "$CALL_JOBS" -n 3 bash -euo pipefail -c 'call_one_chunk "$1" "$2" "$3"' _
        printf '%s\n' "$CHUNKS/"*.bcf > "$CHUNKS/list.txt"
        test "$(wc -l < "$CHUNKS/list.txt")" -eq "$N_CHUNKS"
        bcftools concat --threads "$IO_THREADS" -f "$CHUNKS/list.txt" -Oz -o "$FINAL_VCF.tmp" \
            2> "$LOCAL_LOG_DIR/bcftools_concat.log"
        for part in mpileup call filter; do
            cat "$LOCAL_LOG_DIR"/chunk_*."$part".clog > "$LOCAL_LOG_DIR/bcftools_$part.log" 2>/dev/null || true
        done
        rm -f "$LOCAL_LOG_DIR"/chunk_*.clog
    else
        if [ -n "$CHUNKS" ]; then rm -rf -- "$CHUNKS"; CHUNKS=""; fi
        call_variants "$FINAL_VCF.tmp" -Oz "$IO_THREADS" "$LOCAL_LOG_DIR/bcftools"
        for part in mpileup call filter; do
            mv -f "$LOCAL_LOG_DIR/bcftools.$part.clog" "$LOCAL_LOG_DIR/bcftools_$part.log" 2>/dev/null || true
        done
    fi
    if [ "$VCF_EXT" = tbi ]; then
        tabix -f -p vcf "$FINAL_VCF.tmp"
    else
        tabix -C -f -p vcf "$FINAL_VCF.tmp"
    fi
    test -s "$FINAL_VCF.tmp.$VCF_EXT"
    rm -f "$FINAL_VCF.tbi" "$FINAL_VCF.csi"
    mv -f "$FINAL_VCF.tmp" "$FINAL_VCF"
    mv -f "$FINAL_VCF.tmp.$VCF_EXT" "$FINAL_VCF.$VCF_EXT"
    put_key "$FINAL_VCF.complete" "$call_key|$(signature "$FINAL_VCF" "$FINAL_VCF.$VCF_EXT")"
    if [ -n "$CHUNKS" ]; then rm -rf -- "$CHUNKS"; fi
fi

{
    printf 'index_sec\tqc_align_sec\tcall_sec\ttotal_sec\tcpu\tsamples_parallel\tmap_threads_each\tsort_mem_each\tfastp_stream\n'
    printf '%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\n' "$((INDEX_END-START))" "$((ALIGN_END-INDEX_END))" \
        "$((SECONDS-ALIGN_END))" "$((SECONDS-START))" "$CPU" "$JOBS" "$THREADS" "$SAFE_SORT_MEM" "$STREAM"
} > "$OUT_DIR/qc/performance.tsv"
echo "@@UPSTAGE:done@@ @@@STEP_DONE@@@ $DATA_TYPE 上游完成，共 $((SECONDS-START)) 秒"
echo "VCF $FINAL_VCF"
if [ "$SINGLE_BULK_MODE" = true ]; then echo "样本 $S2_NAME"; else echo "样本顺序 $S1_NAME / $S2_NAME"; fi
