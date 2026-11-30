# Báo cáo Day 16 · Triển khai chatbot trên cloud

## Lượt chạy

| Trường | Giá trị |
| --- | --- |
| Họ tên và MSSV | Trần Đình Nhật Minh — 2A202604083 |
| Ngày thực hiện | 01/12/2026 |
| Cloud và cách triển khai | AWS, nhánh CLI sử dụng CloudFormation; chạy container trên ECS Fargate |
| Tên lab và Region | `day16-nhatminh`; `ap-southeast-2` — Sydney |
| Release, provider và model | `v1`; `openrouter`; `openai/gpt-4.1-mini` |
| Image digest | `sha256:da2ac852ef44d700a03e9af5488376cc7b5fd8e3ac3f22661e427c47d1976401` |

Danh tính triển khai là IAM user `NhatMinh`, sử dụng AWS CLI profile `NhatMinh`. Docker Desktop chạy Linux containers. Cấu hình provider, model và API key được chuẩn bị trong `.env` trên máy cá nhân. Account ID trong các đầu ra bên dưới được thay bằng `<account>`.

Lệnh tạo secret và triển khai từ thư mục gốc của repo trong Git Bash:

```bash
export AWS_PROFILE=NhatMinh
export AWS_REGION=ap-southeast-2
export LAB_NAME=day16-nhatminh
export STUDENT_CIDR="$(curl -4fsS https://checkip.amazonaws.com)/32"

export AWS_LLM_SECRET_ARN="$(./aws/lab.sh create-secret)"
./aws/lab.sh deploy v1
```

ARN của secret do `create-secret` trả về:

```text
arn:aws:secretsmanager:ap-southeast-2:<account>:secret:day16/day16-nhatminh/llm-api-key/openrouter-75K6Go
```

## Deploy và kiểm chứng API

Dòng xác nhận deploy:

```text
Deployed v1 (sha256:da2ac852ef44d700a03e9af5488376cc7b5fd8e3ac3f22661e427c47d1976401). Run aws/lab.sh endpoint to get the task URL.
```

Trạng thái đọc từ AWS sau deploy, trước khi cleanup:

| Thành phần | Kết quả |
| --- | --- |
| CloudFormation stack `day16-nhatminh` | `UPDATE_COMPLETE` |
| ECS service `chatbot`, cluster `day16-nhatminh` | `ACTIVE` |
| Số task | `desired=1`, `running=1`, `pending=0` |
| Deployment hiện tại | `PRIMARY`, `rolloutState=COMPLETED` |
| Task definition | `day16-nhatminh:2` |
| Image trong task definition | `<account>.dkr.ecr.ap-southeast-2.amazonaws.com/day16-nhatminh@sha256:da2ac852ef44d700a03e9af5488376cc7b5fd8e3ac3f22661e427c47d1976401` |

Chạy kiểm chứng trên dịch vụ cloud:

```bash
./aws/lab.sh verify
```

Kết quả từ terminal:

```text
DAY16_SMOKE {"status": "ok", "version": "v1", "model": "openai/gpt-4.1-mini", "provider": "openrouter", "request_id": "c0229ed6bc744467b26e269078b41357", "reply": "Theo ghi chú Day 16, triển khai chatbot trên cloud gồm các bước chính như sau:\n\n- Với AWS: Lưu ảnh container lên ECR, sử dụng ECS để lên lịch dịch vụ, Fargate cung cấp compute, và CloudWatch nhận logs.\n- Với Google Cloud: Lưu ảnh container trong Artifact Registry, dùng Cloud Run để chạy container, và Cloud Logging nhận logs.\n- Về xử lý secrets: Cung cấp credentials khi container khởi động, giữ giá trị credentials không xuất hiện trong ảnh container và logs ứng dụng."}
```

Health check đạt `status=ok`. Release, provider và model đúng với cấu hình; chatbot trả lời có nội dung và có `request_id`.

## Đối chiếu log

CloudWatch log group: `/ecs/day16-nhatminh`.

```bash
./aws/lab.sh logs
```

Dòng log khớp, thời điểm 17:55:29 UTC ngày 30/11/2026, tức **00:55:29 ngày 01/12/2026 (UTC+07:00)**:

```text
2026-11-30T17:55:29.898000+00:00 ecs/chatbot/bfdd122adf3349deb2f0c09bbd770b68 INFO:     chat_ok request_id=c0229ed6bc744467b26e269078b41357 version=v1 latency_ms=7178 tool_calls=3
```

| Trường | Đối chiếu |
| --- | --- |
| `request_id` | `c0229ed6bc744467b26e269078b41357`, khớp kết quả `DAY16_SMOKE` |
| Release | `v1`, khớp response của API |
| Thời gian xử lý trong log | `7178 ms` |
| Số tool calls trong log | `3` |

Response và log cùng `request_id` cho phép truy vết lượt gọi `/chat` từ kết quả kiểm chứng đến ứng dụng trên ECS.

## Danh tính, đường request và secret

**Danh tính deploy.** IAM user `NhatMinh` dùng profile cùng tên để gọi AWS CLI. Policy triển khai được giới hạn theo tên lab và Region `ap-southeast-2`, với quyền quản lý CloudFormation, ECR, ECS, log, execution role và secret của lab. Với secret, user được tạo, xem metadata, xóa và khôi phục các secret có tiền tố `day16/day16-nhatminh/`. Quyền thay đổi mạng được thực hiện thông qua CloudFormation.

**Danh tính runtime.** ECS/Fargate sử dụng execution role `day16-nhatminh-TaskExecutionRole-lQIFbbBXTZZR` để kéo image từ ECR, ghi log vào CloudWatch và đọc đúng secret được cấu hình. Task definition không gắn ECS task role riêng cho ứng dụng; chatbot gọi OpenRouter qua HTTPS bằng API key.

**Đường request.** Máy học viên gọi HTTP đến public IPv4 của ECS task ở cổng `8080`. Security group của lab giới hạn inbound ở IPv4 `/32` của học viên trong `STUDENT_CIDR`. FastAPI xử lý `/chat`; agent có thể gọi `lookup_lab_topic`, gọi model qua OpenRouter bằng HTTPS, rồi trả về câu trả lời kèm `request_id`. Ứng dụng ghi `chat_ok` vào stdout/stderr và ECS chuyển log đến CloudWatch qua driver `awslogs`.

**Secret.** API key ban đầu nằm trong `.env` trên máy cá nhân. Tôi tự tạo secret `day16/day16-nhatminh/llm-api-key/openrouter` trong AWS Secrets Manager bằng `./aws/lab.sh create-secret`; lệnh chỉ in ARN, không in giá trị key. Task definition tham chiếu ARN này qua trường `Secrets`, và ECS inject biến `LLM_API_KEY` khi container khởi động. Giá trị key không được đưa vào Docker image hoặc bằng chứng trong báo cáo. AWS access key được AWS CLI quản lý ngoài project, tách biệt với key OpenRouter.

## Dọn tài nguyên

Sau khi lưu bằng chứng deploy, verify và log, đã chạy từ cùng thư mục clone và cùng cấu hình của lượt deploy:

```bash
./aws/lab.sh destroy
```

Kết quả từ terminal:

```text
cleanup_ok lab=day16-nhatminh
```

Xóa secret tự tạo:

```bash
aws secretsmanager delete-secret --region "$AWS_REGION" --secret-id "$AWS_LLM_SECRET_ARN"
```

Kết quả từ terminal:

```json
{
    "ARN": "arn:aws:secretsmanager:ap-southeast-2:<account>:secret:day16/day16-nhatminh/llm-api-key/openrouter-75K6Go",
    "Name": "day16/day16-nhatminh/llm-api-key/openrouter",
    "DeletionDate": "2026-12-31T00:58:04.844000+07:00"
}
```

Kiểm tra trực tiếp trên AWS sau cleanup:

| Thành phần | Kết quả |
| --- | --- |
| CloudFormation stack `day16-nhatminh` | `ValidationError`: stack không tồn tại |
| ECR repository `day16-nhatminh` | `RepositoryNotFoundException`: repository không tồn tại |
| CloudWatch log group `/ecs/day16-nhatminh` | Không còn log group trùng tên (`[]`) |
| SSM parameter trong namespace `/day16/day16-nhatminh/` | Không còn parameter (`[]`) |
| ECS cluster `day16-nhatminh` | `INACTIVE` |

## Phần tự chọn hoặc lỗi còn gặp

Lượt chạy được ghi nhận trong báo cáo là release `v1`; không thực hiện phần L4 phát hành và quay lui `v1 → v2 → v1`.

Các lỗi đã xử lý trong lượt chạy thử ngày 30/11/2026, trước lượt chạy được báo cáo ở trên:

- Cấu hình ban đầu dùng `us-east-1`, khác Region `ap-southeast-2` của AWS project. Đã cập nhật Region của CLI và ARN tài nguyên trong policy IAM theo Region của project.
- Git Bash chuyển nhầm đường dẫn file và tên tài nguyên AWS khi gọi chương trình Windows. Đã bổ sung chuyển đổi đường dẫn file cho AWS CLI và giữ nguyên tên tài nguyên AWS khi truyền đối số.
- Policy deploy thiếu `cloudformation:GetTemplateSummary`. Đã bổ sung action này trong phạm vi stack của lab.
- Cleanup lần đầu gặp `DELETE_FAILED` tại task definition do `ecs:DeregisterTaskDefinition` không hỗ trợ giới hạn resource theo ARN. Đã tách action thành statement với `Resource: "*"`, giới hạn Region `ap-southeast-2` và chỉ khi CloudFormation gọi; lần chạy lại đã hoàn tất cleanup.

Sau khi đề bài yêu cầu học viên tự tạo secret, đã bổ sung quyền Secrets Manager vào policy deploy và chạy lại toàn bộ lab. Lượt chạy lại không gặp lỗi.
