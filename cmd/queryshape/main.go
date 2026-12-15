// queryshape maps PromQL to a deliberately coarse structural signature.
// Discard literals, labels, metric names, ranges, grouping and parentheses.
// Use only on local, trusted reference expressions, not model output.
package main

import (
	"bufio"
	"fmt"
	"github.com/prometheus/prometheus/promql/parser"
	"os"
	"strings"
)

func shape(e parser.Expr) string {
	switch x := e.(type) {
	case *parser.ParenExpr:
		return shape(x.Expr)
	case *parser.NumberLiteral:
		return "n"
	case *parser.StringLiteral:
		return "s"
	case *parser.MatrixSelector:
		return "range"
	case *parser.VectorSelector:
		return "series"
	case *parser.UnaryExpr:
		return x.Op.String() + shape(x.Expr)
	case *parser.BinaryExpr:
		return "(" + shape(x.LHS) + x.Op.String() + shape(x.RHS) + ")"
	case *parser.AggregateExpr:
		param := ""
		if x.Param != nil {
			param = shape(x.Param) + ","
		}
		return x.Op.String() + "(" + param + shape(x.Expr) + ")"
	case *parser.Call:
		args := make([]string, len(x.Args))
		for i, v := range x.Args {
			args[i] = shape(v)
		}
		return x.Func.Name + "(" + strings.Join(args, ",") + ")"
	default:
		panic(fmt.Sprintf("unsupported reference node %T", e))
	}
}
func main() {
	in := bufio.NewScanner(os.Stdin)
	for in.Scan() {
		e, err := parser.ParseExpr(in.Text())
		if err != nil {
			panic(err)
		}
		fmt.Println(shape(e))
	}
	if err := in.Err(); err != nil {
		panic(err)
	}
}
