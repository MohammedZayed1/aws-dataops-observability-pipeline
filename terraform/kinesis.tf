# Reference the existing Kinesis Data Stream used by Cribl

data "aws_kinesis_stream" "journal" {
  name = "aws-dataops-journal-stream"
}
