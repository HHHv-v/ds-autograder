#include <stdio>
import subprocess #다른 프로세스를 실행하고 출력 결과를 가져올 수 있게 해줌
import os #운영체제 파악, 시스템 내부
import glob #파일들을 배열로 가져와줌
import re #복잡한 문자열 속에서 특정패턴만 추출
import shutil #파일을 복사하거나 폴더 통째로 옮길 때 사용

# define MAX 100와 같은 역할로 고정적으로 사용할 폴더명, 파일명들을 하드코딩하지 않고 맨 위에 모아둠
STUDENT_DIR = "students"
INPUT_PREFIX = "inputs/case"
ANSWER_PREFIX = "outputs/answer"
EXE_NAME = "test.exe" if os.name == 'nt' else "./test.out"
TEMP_C_FILE = "temp_patched.c"

#1.  Window 프로세스 강제 종료 -> 무한루프 방지
def kill_test_exe():
    if os.name == 'nt': #윈도우 환경인지 확인
        try:
         # 명령 프롬프트(cmd)에 강제 종료 명령어 입력
            subprocess.run(["taskkill", "/f", "/im", "test.exe"], 
                           capture_output=True, text=True, check=False)
        except Exception: pass

#2. 한 학생의 채점이 끝나면 그 학생의 test.exe / 임시코드 다 지워야함
def cleanup_files():
    kill_test_exe() # 실행 중인 프로그램 끄기
    # 지워야 할 파일 이름 3개를 리스트로 만들어 하나씩 꺼내기
    for f in [EXE_NAME, TEMP_C_FILE, "in.txt"]:
        if os.path.exists(f): # 진짜 존재하면?
            try: os.remove(f) # 삭제
            except Exception: pass
            
# Visual Studio에서 작성된 코드를 파이썬 메모리로 모두 읽어옴
def patch_c_code(original_path, patched_path):
    try:
    # 학생의 c파일을 읽기 모드로 연다 fopen
        with open(original_path, 'r', encoding='utf-8-sig', errors='ignore') as f:
            code = f.read() # 파일 내용 전체가 거대한 하나의 텍스트가 되어 code 변수에 담김
    except Exception:
        return False
        
   
# 학생들이 vs로 짠 코드를 파이썬이 중간에 가로채서 컴파일러가 에러 없이 작동할 수 있도록 코드를 강제로 수술하는 과정

# 학생들의 c코드 맨 위에 강제로 끼워 넣을 C언어 전처리 매크로
# GCC 컴파일러는 MSVC 전용인 _s가 붙은 함수들을 아예 모르기 때문
    header_injection = """
#ifndef _CRT_SECURE_NO_WARNINGS
#define _CRT_SECURE_NO_WARNINGS
#endif
#include <string.h>

typedef int errno_t;
#define fscanf_s fscanf
#define scanf_s scanf
#define sprintf_s sprintf
#define strcpy_s(dest, size, src) strcpy(dest, src)
"""
# fopen_s 처리 파트
    code = re.sub(
        r'fopen_s\s*\(\s*&([a-zA-Z0-9_]+)\s*,\s*([^,]+)\s*,\s*([^)]+)\s*\)',
        r'((\1 = fopen(\2, \3)) == NULL)', 
        code
    )

    with open(patched_path, 'w', encoding='utf-8') as f:
        f.write(header_injection + code)
    return True
#//--여기까지 pathch_c_code--//





def parse_expected(text):
    """정답 파일 파싱: 빈 줄 제외하고 모든 줄 추출"""
    lines = []
    # 개행기준으로 텍스트를 쪼갠다.
    for line in text.strip().split('\n'):
		    # 빈 줄이면 무시해
        if line.strip():
		        # 다중 띄어쓰기 압축
            lines.append(re.sub(r'\s+', ' ', line.strip()))
    return lines

# 더러운 비정형 텍스트 데이터를 깔끔한 배열로 만들기
def parse_student(text):
    """학생 출력 파싱: 첫 줄은 학번 검사용으로 빼고, 나머지만 반환"""
    # 빈 줄을 모두 제거하고 유효한 줄만 리스트로 만듦 리스트 컴프리헨션
    # 해석: "텍스트를 엔터로 쪼갠 것들(in text.strip().split('\n')) 중에서, 빈 줄이 아닌 것만 골라내어(if line.strip()), 앞뒤 공백을 자른 뒤(line.strip()), 새로운 리스트([...])로 만들어라.
    raw_lines = [line.strip() for line in text.strip().split('\n') if line.strip()]
    
    if not raw_lines:
        return False, [] # 출력 자체가 없는 경우
        
    # 1. 첫 번째 줄(헤더) 분리
    first_line = raw_lines[0]
    
    # 2. 첫 줄에서 '20'으로 시작하는 8자리 이상 숫자(학번) 찾기
    has_id = bool(re.search(r'20\d{6,}', first_line))
    
    # 3. 두 번째 줄부터 실제 데이터로 간주 (다중 공백 정규화)
    data_lines = [re.sub(r'\s+', ' ', line) for line in raw_lines[1:]]
    
    return has_id, data_lines # 여러개 반환

def run_grading():
		# 미리 정답 외우기
    cleanup_files()
    num_cases = len(glob.glob(f"{INPUT_PREFIX}*.txt"))
    if num_cases == 0:
        print("❌ 테스트 케이스 파일이 inputs 폴더에 없습니다.")
        return

    # 정답 데이터 로드 -> 배열에 정답을 다 피싱해서 시작
    all_expected_lines = []
    for i in range(1, num_cases + 1):
        with open(f"{ANSWER_PREFIX}{i}.txt", "r", encoding="utf-8", errors="ignore") as f:
            all_expected_lines.append(parse_expected(f.read()))

    student_files = glob.glob(os.path.join(STUDENT_DIR, "*.c"))
    print(f"🚀 총 {len(student_files)}명의 학생을 채점합니다.\n")
		
		
    for file_path in student_files:# 1차 루프 :: .c파일 순회
        cleanup_files()
        file_name = os.path.basename(file_path)
        print(f"📄 채점 중: {file_name}")

        if not patch_c_code(file_path, TEMP_C_FILE):
            print("   ❌ [결과: 파일 읽기 에러]")
            continue
				
				# c코드를 실행 파일로 gcc temp_patched.c -o test.exe 타이핑
        compile_proc = subprocess.run(
            ["gcc", TEMP_C_FILE, "-o", EXE_NAME, "-D_CRT_SECURE_NO_WARNINGS"],
            capture_output=True, text=True, encoding='utf-8', errors='ignore'
        )
        
        if compile_proc.returncode != 0:
            print("   ❌ [결과: 컴파일 에러]")
            print(f"      {compile_proc.stderr.strip()[:150]}...")
            continue

        passed_count = 0
        has_id_ever = False
				
				## 2차 루프 :: 런타임 및 채점
        for i in range(1, num_cases + 1):
            input_path = f"{INPUT_PREFIX}{i}.txt"
            
            try: shutil.copy(input_path, "in.txt")
            except Exception: pass
            
            try:
                with open(input_path, "r") as f_in:
                    run_proc = subprocess.run(
                        [EXE_NAME], stdin=f_in, capture_output=True, 
                        text=True, timeout=1.5, encoding='utf-8', errors='ignore'
                    )
                
                # )과 나머지 데이터 분리
                has_id, student_data_lines = parse_student(run_proc.stdout)
                
                # 학번 확인 알림 (한 학생당 한 번만 출력되도록 처리)
                if has_id and not has_id_ever:
                    print("   ✅ [학번 확인]")
                    has_id_ever = True

                expected_lines = all_expected_lines[i-1]
                
                # 실제 데이터(두 번째 줄 이후)만 비교
                if student_data_lines == expected_lines:
                    passed_count += 1
                else:
                    print(f"      (Case {i} 오답 - 학생 출력 {len(student_data_lines)}줄 vs 정답 {len(expected_lines)}줄)")

            except subprocess.TimeoutExpired:
                print(f"   ⏰ Case {i}: TIME OUT (무한루프 중단)")
                kill_test_exe()
            except Exception:
                pass
            
            if os.path.exists("in.txt"):
                try: os.remove("in.txt")
                except: pass

        # 최종 결과 출력
        if passed_count == num_cases:
            status = "🏆 [최종 PASS]" if has_id_ever else "🔺 [FAIL] 학번 없음 (데이터는 통과)"
            print(f"   {status} ({passed_count}/{num_cases})")
        else:
            print(f"   ❌ [최종 FAIL] ({passed_count}/{num_cases} 통과)")

    cleanup_files()
    print("\n🏁 모든 채점 완료!")
    
# int main(void)
if __name__ == "__main__":
    run_grading()